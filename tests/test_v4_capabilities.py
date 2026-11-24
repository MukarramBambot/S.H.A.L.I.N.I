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
    assert names=={'read_text_file','file_metadata','write_text_file'}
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
