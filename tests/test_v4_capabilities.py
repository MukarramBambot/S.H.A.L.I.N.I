import json
from dataclasses import FrozenInstanceError
from tempfile import TemporaryDirectory
from pathlib import Path
import pytest
from brain.contracts import ContractError
from brain.contracts.tools import ToolSpec
from tools.capabilities import CapabilityRegistry
from tests.test_v4_memory import world,req,call,data
import tests.test_v4_memory as fixtures
from brain.contracts.reasoning import VERSION

@pytest.fixture
def tmp_path():
    with TemporaryDirectory(prefix="phase06-qa-",dir=Path.cwd()) as directory:
        yield Path(directory)

@pytest.fixture(autouse=True)
def enabled(monkeypatch):
    original=fixtures.memory_runtime
    monkeypatch.setattr(fixtures,'memory_runtime',lambda *a,**kw:original(*a,**kw,reasoning=True,capabilities=CapabilityRegistry()))

def execute(runtime,root,steps,**kw):
    return call(runtime,root,text='/reason '+json.dumps({'version':VERSION,'steps':steps}),**kw)

def tool(name,**arguments):return {'op':'tool','name':name,'arguments':arguments}

def test_registry_immutable_duplicates_versions():
    spec=ToolSpec('read_text_file',('path',),'read')
    with pytest.raises(FrozenInstanceError):spec.effect='write'
    with pytest.raises(ContractError):CapabilityRegistry([spec,spec])
    with pytest.raises(ContractError):ToolSpec('read_text_file',('path',),'read',version='future')
    with pytest.raises(ContractError):CapabilityRegistry([ToolSpec('read_text_file',('path',),'write')])
    with pytest.raises(ContractError):CapabilityRegistry(enabled=[]).lookup('read_text_file')

def test_discovery_and_direct_denial(world):
    make,_=world;root,_,_,runtime,core=make()
    out=data(execute(runtime,root,[{'op':'discover_tools'}]))
    names={x['name'] for x in json.loads(out['results'][0]['value'])}
    assert names=={'read_text_file','file_metadata','write_text_file','list_directory','create_directory'}
    with pytest.raises(ContractError):core.capabilities.discover(core,req(root))

@pytest.mark.parametrize('name',['shell','open_app','make_folder','delete_file','list_dir','powershell'])
def test_disabled_operations(world,name):
    make,_=world;root,_,_,runtime,_=make()
    assert execute(runtime,root,[tool(name)]).response.error.code=='tool_not_authorized'

def test_read_metadata_and_write_real_ntfs(world):
    make,_=world;root,_,_,runtime,_=make(confirm=lambda *a:True)
    out=execute(runtime,root,[dict(tool('write_text_file',path='proof.txt',content='exact'),step_id='a'),
        dict(tool('read_text_file',path='proof.txt'),depends_on=['a']),tool('file_metadata',path='proof.txt')])
    assert out.response.error is None and out.verified_effects>=1
    assert (root/'proof.txt').read_text()=='exact'
    results=data(out)['results'];assert json.loads(next(x['value'] for x in results if x['claim_id']=='2'))['text']=='exact'

def test_denied_mutation_and_read(world):
    make,_=world;root,_,_,runtime,_=make(confirm=lambda *a:False);(root/'secret.txt').write_text('secret')
    assert execute(runtime,root,[tool('write_text_file',path='proof.txt',content='x')]).response.error
    assert not (root/'proof.txt').exists()
    assert execute(runtime,root,[tool('read_text_file',path='secret.txt')]).response.error

@pytest.mark.parametrize('path',['../escape.txt',r'\\server\share\x',r'C:\Windows\x','safe.txt:stream',r'\\?\C:\x','CON','secret.db'])
def test_paths_rejected_before_consent(world,path):
    calls=[];make,_=world;root,_,_,runtime,_=make(confirm=lambda *a:calls.append(a))
    assert execute(runtime,root,[tool('read_text_file',path=path)]).response.error
    assert not calls

@pytest.mark.parametrize('extra',[{'approval':True},{'context':{}},{'owner':'other'}])
def test_forged_arguments(world,extra):
    make,_=world;root,_,_,runtime,_=make(confirm=lambda *a:True)
    assert execute(runtime,root,[tool('write_text_file',path='x.txt',content='x',**extra)]).response.error

def test_scope_and_revoked_consent(world):
    make,_=world;root,_,_,runtime,core=make(confirm=lambda *a:True);(root/'x.txt').write_text('x')
    assert execute(runtime,root,[tool('read_text_file',path='x.txt')],user='other').response.error
    def revoke(*a):core.permissions.scope_current=lambda:False;return True
    core.permissions.confirm=revoke
    assert execute(runtime,root,[tool('read_text_file',path='x.txt')]).response.error

def test_large_output_and_bad_encoding(world):
    make,_=world;root,_,_,runtime,_=make(confirm=lambda *a:True)
    (root/'large.txt').write_text('a'*4097);(root/'bad.txt').write_bytes(b'\xff')
    assert execute(runtime,root,[tool('read_text_file',path='large.txt')]).response.error.code=='output_limit'
    assert execute(runtime,root,[tool('read_text_file',path='bad.txt')]).response.error.code=='invalid_encoding'

def test_failed_prerequisite_does_not_prompt(world):
    calls=[];make,_=world;root,_,_,runtime,_=make(confirm=lambda *a:calls.append(a))
    out=execute(runtime,root,[{'step_id':'a','op':'calculate','expression':'1/0'},
        dict(tool('write_text_file',path='x.txt',content='x'),depends_on=['a'])])
    assert out.response.status=='failed' and not calls and not (root/'x.txt').exists()

def test_replayed_request_no_second_consent(world):
    calls=[];make,_=world;root,_,_,runtime,_=make(confirm=lambda *a:(calls.append(a),True)[1])
    text='/reason '+json.dumps({'version':VERSION,'steps':[tool('write_text_file',path='x.txt',content='x')]})
    request=req(root,text)
    first=runtime.submit(request,route='core').result(4)
    assert first.response.error is None
    try:runtime.submit(request,route='core').result(4)
    except ContractError:pass
    assert len(calls)==1 and (root/'x.txt').read_text()=='x'


def test_postcommit_observation_failure_blocks_dependents(world,monkeypatch):
    import tools.strict_write as strict
    make,_=world;root,_,_,runtime,_=make(confirm=lambda *a:True)
    monkeypatch.setattr(strict,'execute_strict_write',lambda *a:{'status':'verified','observation_error':'journal_failure'})
    out=execute(runtime,root,[dict(tool('write_text_file',path='x.txt',content='x'),step_id='a'),
        dict(tool('read_text_file',path='x.txt'),depends_on=['a'])])
    assert out.response.error.code=='commit_outcome_unknown' and out.uncertain_effect

def test_cancelled_consent_cannot_write(world):
    make,_=world;root,_,_,runtime,core=make()
    request=req(root,'/reason '+json.dumps({'version':VERSION,'steps':[tool('write_text_file',path='x.txt',content='x')]}))
    def confirm(*args):request.cancellation.cancel();return True
    core.permissions.confirm=confirm
    assert runtime.submit(request,route='core').result(4).response.status=='cancelled'
    assert not (root/'x.txt').exists()


def test_measured_dispatch(world):
    from time import perf_counter
    import statistics,psutil,os
    make,_=world;root,_,_,runtime,core=make(confirm=lambda *a:True);samples={}
    before=psutil.Process().memory_info().rss
    for name in ('write_text_file','read_text_file','file_metadata'):
        measured=[]
        for index in range(10):
            args={'path':'benchmark.txt'}
            if name=='write_text_file':args['content']='nonprivate QA '+str(index)
            at=perf_counter();out=execute(runtime,root,[tool(name,**args)]);measured.append(perf_counter()-at)
            assert out.response.error is None
        samples[name]={'n':10,'p50':statistics.median(measured),'p95':max(measured)}
    samples['rss_before']=before;samples['rss_after']=psutil.Process().memory_info().rss
    samples['peak_wset']=getattr(psutil.Process().memory_info(),'peak_wset',None)
    Path(os.environ['TEMP'],'shalini06-benchmark.json').write_text(json.dumps(samples,indent=2))


@pytest.mark.parametrize('code',['disk_full','access_denied','commit_outcome_unknown'])
def test_stable_write_failures(world,monkeypatch,code):
    import tools.strict_write as strict
    make,_=world;root,_,_,runtime,_=make(confirm=lambda *a:True)
    monkeypatch.setattr(strict,'execute_strict_write',lambda *a:{'status':'unknown' if code=='commit_outcome_unknown' else 'rejected','error':code})
    out=execute(runtime,root,[tool('write_text_file',path='x.txt',content='x')])
    assert out.response.error.code==code and not (root/'x.txt').exists()


def test_directory_create_list_and_replay(world):
    make,_=world; prompts=[]
    root,_,_,runtime,_=make(confirm=lambda *a:(prompts.append(a),True)[1])
    request=req(root,'/reason '+json.dumps({'version':VERSION,'steps':[
        dict(tool('create_directory',path='folder'),step_id='mkdir'),
        dict(tool('list_directory',path='folder'),depends_on=['mkdir'])]}))
    result=runtime.submit(request,route='core').result(4)
    assert result.response.error is None and result.verified_effects==1
    assert (root/'folder').is_dir()
    assert json.loads(data(result)['results'][1]['value'])=={'entries':[]}
    count=len(prompts)
    try: runtime.submit(request,route='core').result(4)
    except ContractError: pass
    assert len(prompts)==count
    (root/'folder'/'z.txt').write_text('x');(root/'folder'/'A').mkdir()
    result=execute(runtime,root,[tool('list_directory',path='folder')])
    assert json.loads(data(result)['results'][0]['value'])=={'entries':[
        {'name':'A','type':'directory'},{'name':'z.txt','type':'file'}]}


@pytest.mark.parametrize('name',['list_directory','create_directory'])
@pytest.mark.parametrize('path',['../escape',r'\\server\share',r'\\?\C:\escape','folder:stream','CON','folder/../bad'])
def test_directory_unsafe_paths(world,name,path):
    make,_=world;prompts=[];root,_,_,runtime,_=make(confirm=lambda *a:prompts.append(a))
    assert execute(runtime,root,[tool(name,path=path)]).response.error
    assert not prompts


@pytest.mark.parametrize('existing',['file','directory','missing_parent'])
def test_directory_creation_conflicts(world,existing):
    make,_=world;root,_,_,runtime,_=make(confirm=lambda *a:True)
    path='target'
    if existing=='file':(root/path).write_text('original')
    if existing=='directory':(root/path).mkdir()
    if existing=='missing_parent':path='missing/leaf'
    result=execute(runtime,root,[tool('create_directory',path=path)])
    assert result.response.error.code==('file_not_found' if existing=='missing_parent' else 'target_exists')
    if existing=='file':assert (root/path).read_text()=='original'
    assert not (root/'missing').exists()


@pytest.mark.parametrize('name',['list_directory','create_directory'])
def test_directory_denial(world,name):
    make,_=world;root,_,_,runtime,_=make(confirm=lambda *a:False)
    (root/'folder').mkdir()
    assert execute(runtime,root,[tool(name,path='folder' if name=='list_directory' else 'new')]).response.error
    assert not (root/'new').exists()


def test_directory_output_limits(world):
    make,_=world;root,_,_,runtime,_=make(confirm=lambda *a:True)
    folder=root/'folder';folder.mkdir()
    for i in range(65):(folder/str(i)).touch()
    assert execute(runtime,root,[tool('list_directory',path='folder')]).response.error.code=='output_limit'
    for item in folder.iterdir():item.unlink()
    for i in range(30):(folder/(str(i)+'x'*110)).touch()
    assert execute(runtime,root,[tool('list_directory',path='folder')]).response.error.code=='output_limit'


def test_directory_root_listing(world):
    make,_=world;root,_,_,runtime,_=make(confirm=lambda *a:True)
    result=execute(runtime,root,[tool('list_directory',path='.')])
    entries=json.loads(data(result)['results'][0]['value'])['entries']
    assert all('/' not in row['name'] and '\\' not in row['name'] for row in entries)


@pytest.mark.parametrize('mode',['cancel','revoke','deadline'])
def test_directory_consent_invalidated(world,mode):
    make,_=world;root,_,_,runtime,core=make()
    request=req(root,'/reason '+json.dumps({'version':VERSION,'steps':[tool('create_directory',path='new')]}))
    def confirm(*a):
        if mode=='cancel':request.cancellation.event.set()
        elif mode=='revoke':core.permissions.confirm=None
        else:core.permissions.clock=type('Expired',(),{'now':lambda self:request.deadline+1})()
        return True
    core.permissions.confirm=confirm
    assert runtime.submit(request,route='core').result(4).response.error
    assert not (root/'new').exists()


def test_directory_junction_rejected(world):
    import subprocess
    make,_=world;root,_,_,runtime,_=make(confirm=lambda *a:True)
    (root/'outside').mkdir();link=root/'junction'
    subprocess.run(['cmd','/c','mklink','/J',str(link),str(root/'outside')],check=True,capture_output=True)
    try:
        assert execute(runtime,root,[tool('list_directory',path='junction')]).response.error.code=='unsafe_target'
        assert execute(runtime,root,[tool('create_directory',path='junction/new')]).response.error.code=='unsafe_target'
        assert not (root/'outside'/'new').exists()
    finally:link.rmdir()


def test_directory_parent_substitution_during_consent(world):
    make,_=world;root,_,_,runtime,core=make();(root/'parent').mkdir()
    def confirm(*a):
        (root/'parent').rename(root/'old');(root/'parent').mkdir();return True
    core.permissions.confirm=confirm
    assert execute(runtime,root,[tool('create_directory',path='parent/new')]).response.error.code=='stale_target'
    assert not (root/'parent'/'new').exists() and not (root/'old'/'new').exists()


def test_directory_rollback_after_staging(tmp_path):
    from tools.strict_write import _writer
    from tools.windows_write import WriteRejected
    writer=_writer();parent=writer.directory_snapshot(tmp_path);checks=[]
    def cancel():
        checks.append(1)
        if len(checks)==2:raise WriteRejected('cancelled')
    with pytest.raises(WriteRejected,match='cancelled'):
        writer.create_directory(tmp_path/'rolled-back',parent,1000,cancel)
    assert not (tmp_path/'rolled-back').exists()


def test_directory_postcommit_uncertainty_and_replay(world,monkeypatch):
    import tools.strict_write as strict
    make,_=world;root,_,_,runtime,_=make(confirm=lambda *a:True)
    monkeypatch.setattr('brain.request_events.report_committed',lambda:'observer_failed')
    request=req(root,'/reason '+json.dumps({'version':VERSION,'steps':[tool('create_directory',path='uncertain')]}))
    result=runtime.submit(request,route='core').result(4)
    assert result.response.error.code=='commit_outcome_unknown' and (root/'uncertain').is_dir()
    try:runtime.submit(request,route='core').result(4)
    except ContractError:pass
    assert (root/'uncertain').is_dir()


def test_directory_listing_reparse_entry_not_followed(world):
    import subprocess
    make,_=world;root,_,_,runtime,_=make(confirm=lambda *a:True)
    (root/'listed').mkdir();(root/'outside').mkdir();(root/'outside'/'private').touch()
    link=root/'listed'/'link'
    subprocess.run(['cmd','/c','mklink','/J',str(link),str(root/'outside')],check=True,capture_output=True)
    try:
        result=execute(runtime,root,[tool('list_directory',path='listed')])
        assert json.loads(data(result)['results'][0]['value'])=={'entries':[{'name':'link','type':'reparse'}]}
    finally:link.rmdir()


@pytest.mark.parametrize('code',['disk_full','access_denied','commit_outcome_unknown'])
def test_directory_native_errors(world,monkeypatch,code):
    from tools.strict_write import _writer
    from tools.windows_write import WriteRejected
    make,_=world;root,_,_,runtime,_=make(confirm=lambda *a:True)
    def fail(*a):raise WriteRejected(code)
    monkeypatch.setattr(_writer(),'create_directory',fail)
    assert execute(runtime,root,[tool('create_directory',path='failure')]).response.error.code==code
    assert not (root/'failure').exists()


def test_directory_resource_revoked_during_consent(world,monkeypatch):
    make,_=world;root,_,_,runtime,core=make()
    def deny(*a):raise ContractError('resource_limit')
    def confirm(*a):monkeypatch.setattr(core.model,'_check',deny);return True
    core.permissions.confirm=confirm
    assert execute(runtime,root,[tool('create_directory',path='denied')]).response.error.code=='resource_limit'
    assert not (root/'denied').exists()


def test_directory_listing_entry_errors(tmp_path,monkeypatch):
    import tools.windows_write as native
    from contextlib import contextmanager
    writer=native.WindowsWriter();observed=writer.directory_snapshot(tmp_path)
    class Entry:
        def __init__(self,name,error):self.name,self.error=name,error
        def stat(self,*,follow_symlinks):
            assert not follow_symlinks
            raise self.error
    @contextmanager
    def entries(path):
        yield iter([Entry('missing',FileNotFoundError()),Entry('locked',PermissionError())])
    with monkeypatch.context() as patch:
        patch.setattr(native.os,'scandir',entries)
        assert writer.list_directory(tmp_path,observed,lambda:None)=={'entries':[
            {'name':'locked','type':'inaccessible'},{'name':'missing','type':'disappeared'}]}


def test_directory_pin_blocks_rename(tmp_path):
    from tools.strict_write import _writer
    folder=tmp_path/'folder';folder.mkdir()
    with _writer()._pin(folder):
        with pytest.raises(OSError):folder.rename(tmp_path/'renamed')
    assert folder.is_dir()


def test_directory_failed_postcondition_is_unknown(tmp_path,monkeypatch):
    from tools.windows_write import WindowsWriter,WriteRejected
    from contextlib import contextmanager
    writer=WindowsWriter();parent=writer.directory_snapshot(tmp_path);original=writer._pin
    target=tmp_path/'created'
    @contextmanager
    def pin(path):
        if path==target:raise OSError('postcondition unavailable')
        with original(path) as result:yield result
    monkeypatch.setattr(writer,'_pin',pin)
    with pytest.raises(WriteRejected,match='commit_outcome_unknown'):
        writer.create_directory(target,parent,1000,lambda:None)
    assert target.is_dir()


def test_directory_native_commit_uncertainty(tmp_path,monkeypatch):
    from tools.windows_write import WindowsWriter,WriteRejected
    writer=WindowsWriter();parent=writer.directory_snapshot(tmp_path)
    def fail(*a):raise OSError('commit status unavailable')
    monkeypatch.setattr(writer,'commit',fail)
    with pytest.raises(WriteRejected,match='commit_outcome_unknown'):
        writer.create_directory(tmp_path/'uncertain',parent,1000,lambda:None)
    assert not (tmp_path/'uncertain').exists()


def test_directory_cross_owner_and_schema(world):
    make,_=world;prompts=[];root,_,_,runtime,_=make(confirm=lambda *a:(prompts.append(a),True)[1])
    for name in ('list_directory','create_directory'):
        assert execute(runtime,root,[tool(name,path='folder')],user='other').response.error
        assert execute(runtime,root,[tool(name,path='folder',recursive=True)]).response.error.code=='invalid_tool_arguments'
    assert not prompts


def test_directory_case_insensitive_lookup(world):
    make,_=world;root,_,_,runtime,_=make(confirm=lambda *a:True)
    (root/'MixedCase').mkdir()
    assert execute(runtime,root,[tool('create_directory',path='mixedcase/Leaf')]).response.error is None
    assert (root/'MixedCase'/'Leaf').is_dir()
    assert execute(runtime,root,[tool('list_directory',path='MIXEDCASE')]).response.error is None


def test_directory_listing_parent_substitution(world):
    make,_=world;root,_,_,runtime,core=make();(root/'folder').mkdir()
    def confirm(*a):
        (root/'folder').rename(root/'old');(root/'folder').mkdir();return True
    core.permissions.confirm=confirm
    assert execute(runtime,root,[tool('list_directory',path='folder')]).response.error.code=='stale_target'


def test_directory_unexpected_io_is_redacted(world,monkeypatch):
    from tools.strict_write import _writer
    make,_=world;root,_,_,runtime,_=make(confirm=lambda *a:True)
    def fail(*a):raise OSError('private outside path')
    monkeypatch.setattr(_writer(),'create_directory',fail)
    result=execute(runtime,root,[tool('create_directory',path='failure')])
    assert result.response.error.code=='filesystem_error'
    assert 'private outside path' not in repr(result.response)


def test_directory_expired_request_does_not_prompt(world):
    make,_=world;prompts=[];root,_,_,runtime,_=make(confirm=lambda *a:prompts.append(a))
    try:
        result=execute(runtime,root,[tool('create_directory',path='expired')],seconds=-1)
        assert result.response.error
    except ContractError:pass
    assert not prompts and not (root/'expired').exists()
