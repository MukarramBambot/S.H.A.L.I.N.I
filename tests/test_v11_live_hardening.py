"""V1.1 regression checks for live-audit defects."""
import json
import pytest
from tests.test_ib01_independent_core import ib_world,tmp_path,_req
from brain.cognition.intent import CommandRegistry

@pytest.mark.parametrize('text,intent',[('Help.','help'),('What can you do?','help'),('Inspect my Python project.','inspect_project'),('commands!','help')])
def test_sentence_aliases(text,intent):
    parsed=CommandRegistry().parse(text)
    assert parsed.status=='matched' and parsed.intent==intent

@pytest.mark.parametrize('text,key,value',[('file info report.py.','path','report.py.'),('calculate 1 + 2.','expression','1 + 2.'),('recall fact?','query','fact?'),('list directory ../','path','../')])
def test_arguments_are_not_punctuation_normalized(text,key,value):
    assert CommandRegistry().parse(text).arguments[key]==value

@pytest.mark.parametrize('text',['help execute cmd','Inspect my Python project; erase everything','Inspect my Python project save secrets','hello unknown'])
def test_unsupported_suffixes_remain_unsupported(text):
    assert CommandRegistry().parse(text).status=='unsupported'

@pytest.mark.parametrize('legacy',[False,True])
def test_memory_consent_canonical_and_legacy(ib_world,legacy):
    calls=[]
    def canonical(tool,summary,caller):
        calls.append((tool,summary,caller));return tool=='memory' and caller=='u' and summary['scope']['project']=='p'
    def old(preview):calls.append(preview);return preview.scope.owner=='u'
    root,_,_,runtime,_,_=ib_world(confirm=old if legacy else canonical)
    result=runtime.submit(_req(root,'/memory '+json.dumps({'action':'create','id':'proof','content':'blue'})),route='core').result(4)
    assert result.response.error is None and len(calls)==1

@pytest.mark.parametrize('kind',['deny','exception','signature','missing'])
def test_memory_consent_fails_closed(ib_world,kind):
    calls=[]
    def bad(*args):calls.append(args);raise TypeError('callback body failure, never retry')
    callback={'deny':lambda *a:False,'exception':bad,'signature':lambda a,b:True,'missing':None}[kind]
    root,_,_,runtime,_,_=ib_world(confirm=callback)
    result=runtime.submit(_req(root,'/memory '+json.dumps({'action':'create','id':'denied','content':'x'})),route='core').result(4)
    assert result.response.error
    if kind=='exception':assert len(calls)==1


def test_quoted_path_spacing_is_preserved():
    assert CommandRegistry().parse('file info "two  spaces.py"').arguments['path']=='two  spaces.py'


def test_fresh_independent_import_with_neural_dependencies_unavailable():
    import subprocess,sys
    code='''import importlib.abc, sys
class Missing(importlib.abc.MetaPathFinder):
 def find_spec(self, name, path=None, target=None):
  if name.split('.')[0] in ('tensorflow','torch','llama_cpp') or name=='brain.inference.llama_backend':
   raise ModuleNotFoundError(name)
sys.meta_path.insert(0,Missing())
from brain.independent_core import IndependentCore
assert 'brain.inference.llama_backend' not in sys.modules
assert not any(x.startswith(('tensorflow','torch','llama_cpp')) for x in sys.modules)
print('model-free import verified')
'''
    out=subprocess.run([sys.executable,'-c',code],capture_output=True,text=True,timeout=30)
    assert out.returncode==0,out.stderr
    assert 'model-free import verified' in out.stdout


def test_inspection_reports_truncation_instead_of_complete_project(ib_world):
    from tools.capabilities import CapabilityRegistry
    root,_,_,runtime,_,_=ib_world(confirm=lambda *a:True,capabilities=CapabilityRegistry())
    for index in range(17):(root/f'm{index}.py').write_text('def example(): return 1\n')
    response=runtime.submit(_req(root,'inspect project'),route='core').result(8).response
    assert response.error is None
    summary=json.loads(response.text)['data']['summary']
    assert summary['module_count']==16 and summary['truncated'] is True
    assert summary['recursive'] is False and summary['file_limit']==16
