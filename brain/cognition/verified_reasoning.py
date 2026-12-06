"""Opt-in deterministic claims over the existing admitted memory/Core service.

/reason accepts version and 1..4 bounded DAG steps. No recursive/generated plan,
side effects, implicit tool selection, or model certification. Ordinary text uses
MemoryCore's existing T1 path and remains unverified.
"""
from dataclasses import asdict
from fractions import Fraction
import json
import operator
import re

from brain.contracts import BrainResponse, ContractError, ErrorInfo, StreamEvent
from brain.contracts.reasoning import VERSION, ReasoningBudget, VerificationResult
from brain.contracts.memory import MemoryQuery, ERRORS, require_memory_admission
from brain.knowledge.context_service import MemoryCore
from brain.knowledge.context_store import canonical

_NUMBER = r'[+-]?\d{1,24}(?:\.\d{1,12})?'
_EXPRESSION = re.compile(rf'({_NUMBER})\s*([+*/-])\s*({_NUMBER})', re.ASCII)
_OPS = {'+': operator.add, '-': operator.sub, '*': operator.mul, '/': operator.truediv}

def calculate(expression):
    if type(expression) is not str or len(expression) > 100:
        raise ContractError('invalid_request')
    match = _EXPRESSION.fullmatch(expression.strip())
    if not match: raise ContractError('invalid_request')
    left, symbol, right = match.groups()
    try: return str(_OPS[symbol](Fraction(left), Fraction(right)))
    except ZeroDivisionError as exc: raise ContractError('invalid_request') from exc

class ReasoningCore(MemoryCore):
    budget = ReasoningBudget()

    def _reason(self, request):
        self._check(request)
        if len(request.content.encode('utf-8')) > self.budget.payload_bytes:
            raise ContractError('invalid_request')
        plan = strict_json(request.content[8:])
        if (type(plan) is not dict or set(plan) != {'version', 'steps'} or plan['version'] != VERSION
                or type(plan['steps']) is not list or not 1 <= len(plan['steps']) <= self.budget.steps):
            raise ContractError('invalid_request')
        ordered = order_steps(plan['steps'])
        results = []; dependencies = {}; evidence = []; values = {}; statuses = {}; sources = {}
        def validate():
            self._check(request)
            self.model._check(request)  # Existing RAM/deadline checks, no model load.
            self.store.validate_dependencies(request, tuple(dependencies.items()), lambda:self._check(request))
        def resolve(value):
            if type(value) is dict and set(value) == {'ref'}:
                return values[value['ref']]
            return value
        for claim_id, step, needs in ordered:
            validate()
            inherited = set().union(*(sources[n] for n in needs)) if needs else set()
            if any(statuses[n] != 'verified' for n in needs):
                result = VerificationResult('blocked', 'prerequisite_not_verified', 'none'); actual = None
            else:
                op = step['op']; actual = None
                try:
                    if op in ('tool','discover_tools'):
                        registry=getattr(self,'capabilities',None)
                        if registry is None:raise ContractError('tool_not_authorized')
                        if op=='discover_tools': actual=registry.discover(self,request)
                        else: actual=registry.execute(self,request,step['name'],step['arguments'])
                        result=VerificationResult('verified',canonical(actual),'structured_check')
                    elif op == 'calculate':
                        if 'expression' in step: actual = number(calculate(step['expression']))
                        else:
                            left, right = number(resolve(step['left'])), number(resolve(step['right']))
                            if step['operator'] not in _OPS: raise ContractError('invalid_request')
                            actual = bounded_number(_OPS[step['operator']](left, right))
                        result = VerificationResult('verified', str(actual), 'rational_arithmetic')
                    elif op in ('equal','compare','all','any','contains'):
                        if op == 'equal': actual = typed_equal(resolve(step['left']), resolve(step['right']))
                        elif op == 'compare':
                            ops = {'eq':operator.eq,'lt':operator.lt,'le':operator.le,'gt':operator.gt,'ge':operator.ge,'ne':operator.ne}
                            if step['operator'] not in ops: raise ContractError('invalid_request')
                            actual = ops[step['operator']](number(resolve(step['left'])),number(resolve(step['right'])))
                        elif op in ('all','any'):
                            items = [resolve(x) for x in step['values']]
                            if not items or len(items)>4 or any(type(x) is not bool for x in items): raise ContractError('invalid_request')
                            actual = all(items) if op == 'all' else any(items)
                        else:
                            items = resolve(step['collection'])
                            if type(items) is not list or len(items)>32: raise ContractError('invalid_request')
                            actual = any(typed_equal(resolve(step['value']),x) for x in items)
                        result = VerificationResult('verified', str(actual).lower(), 'structured_check')
                    elif op in ('quote','lookup','field','has_field','field_equal'):
                        if op == 'lookup': records = [(x.record,x.method) for x in self.store.search(request,MemoryQuery(step['query']),lambda:self._check(request))]
                        else:
                            try: records = [(self.store.get(request,step['id'],lambda:self._check(request)),'exact-id')]
                            except ContractError as exc:
                                if exc.code not in ('memory_not_found','memory_expired'): raise
                                records = []
                        if len(evidence)+len(records)>self.budget.evidence: raise ContractError('memory_capacity_exceeded')
                        for record,method in records:
                            if record.category!='explicit': raise ContractError('memory_access_denied')
                            if record.record_id in dependencies and dependencies[record.record_id]!=record.revision: raise ContractError('memory_conflict')
                            dependencies[record.record_id]=record.revision;inherited.add(record.record_id)
                            evidence.append({'record':asdict(record),'method':method,'trust':'untrusted_source'})
                        if not records: result=VerificationResult('missing','','none')
                        elif len({r.content for r,_ in records})>1: result=VerificationResult('conflicted','Multiple source values; clarify record ID.','none')
                        elif op in ('quote','lookup'): result=VerificationResult('grounded',records[0][0].content,'source_match')
                        else:
                            obj=strict_json(records[0][0].content)
                            if type(obj) is not dict or type(step['field']) is not str or len(step['field'])>128: raise ContractError('invalid_request')
                            present=step['field'] in obj
                            if op=='has_field': actual=present
                            elif not present:
                                result=VerificationResult('missing','field_not_found','none')
                            else:
                                actual=obj[step['field']]
                                if type(actual) not in (str,int,bool,type(None)): raise ContractError('invalid_request')
                                if op=='field_equal':actual=typed_equal(actual,resolve(step['value']))
                            if op=='has_field' or present: result=VerificationResult('verified',canonical(actual),'structured_check')
                    else: result=VerificationResult('unsupported','','none')
                except (ZeroDivisionError, ValueError, TypeError, KeyError) as exc:
                    result=VerificationResult('failed','invalid_request','none')
                except ContractError as exc:
                    if exc.code!='invalid_request': raise
                    result=VerificationResult('failed','invalid_request','none')
            validate()
            statuses[claim_id]=result.status;values[claim_id]=actual;sources[claim_id]=inherited
            results.append(dict(asdict(result),claim_id=claim_id,evidence=[{'id':x,'revision':dependencies[x]} for x in sorted(inherited)]))
        validate()
        value=canonical({'version':VERSION,'results':results,'evidence':evidence})
        if len(value.encode('utf-8'))>self.budget.payload_bytes:raise ContractError('memory_capacity_exceeded')
        failed=any(x['status'] in ('failed','blocked') for x in results)
        return BrainResponse(request.metadata,'failed' if failed else 'completed',value,
                             'verified' if all(x['status']=='verified' for x in results) else 'unverified',
                             error=ErrorInfo('invalid_request') if failed else None)

    def stream(self, request):
        require_memory_admission(request)
        if not request.content.startswith('/reason '):
            yield from super().stream(request)
            return
        yield StreamEvent(request.metadata, 0, 'started')
        try: response = self._reason(request)
        except Exception as exc:
            code = exc.code if isinstance(exc, ContractError) and exc.code in ERRORS | {'invalid_request','resource_limit','backend_shutdown_incomplete','generation_timeout','tool_not_authorized','invalid_tool_arguments','tool_execution_failed','file_not_found','stale_target','output_limit','invalid_encoding','file_access_failed','approval_denied','approval_expired','unsafe_target','unsupported_filesystem','commit_outcome_unknown','disk_full','access_denied','filesystem_error','destination_too_large','write_failed','target_exists','program_identity_invalid','program_failed','program_verification_failed','shutdown_incomplete','worker_capacity','worker_unresponsive','worker_start_failed','worker_crashed','ipc_failure','approval_mismatch','scope_changed','invalid_arguments','internal_error'} else 'backend_failure'
            status = code if code in ('cancelled', 'deadline_exceeded') else 'failed'
            response = BrainResponse(request.metadata, status, error=ErrorInfo(code))
        yield StreamEvent(request.metadata, 1, response.status if response.status != 'failed' else 'failed', response=response)


def strict_json(text):
    def pairs(items):
        out={}
        for k,v in items:
            if k in out:raise ValueError('duplicate key')
            out[k]=v
        return out
    def invalid(x):raise ValueError('nonfinite')
    try:
        value=json.loads(text,object_pairs_hook=pairs,parse_constant=invalid)
        stack=[(value,0)];count=0
        while stack:
            item,depth=stack.pop();count+=1
            if depth>8 or count>256:raise ValueError('structure limit')
            if isinstance(item,(dict,list)):
                if len(item)>32:raise ValueError('collection limit')
                stack.extend((x,depth+1) for x in (item.values() if isinstance(item,dict) else item))
        return value
    except (ValueError,RecursionError,TypeError) as exc:raise ContractError('invalid_request') from exc

def bounded_number(value):
    if value.numerator.bit_length()>256 or value.denominator.bit_length()>256:raise ContractError('invalid_request')
    return value

def number(value):
    if type(value) is Fraction:return bounded_number(value)
    if type(value) is int:
        if value.bit_length()>128:raise ContractError('invalid_request')
        return Fraction(value)
    if type(value) is not str or len(value)>100 or not re.fullmatch(r'[+-]?\d{1,40}(?:/\d{1,40}|\.\d{1,24})?',value,re.ASCII):raise ContractError('invalid_request')
    return bounded_number(Fraction(value))

def typed_equal(left,right):
    if type(left) is Fraction or type(right) is Fraction:
        return number(left)==number(right)
    return canonical(left)==canonical(right)

def order_steps(steps):
    fields={'tool':[{'op','name','arguments'}],'discover_tools':[{'op'}],'calculate':[{'op','expression'},{'op','operator','left','right'}],
            'equal':[{'op','left','right'}],'compare':[{'op','operator','left','right'}],
            'all':[{'op','values'}],'any':[{'op','values'}],'contains':[{'op','collection','value'}],
            'quote':[{'op','id'}],'lookup':[{'op','query'}],'field':[{'op','id','field'}],
            'has_field':[{'op','id','field'}],'field_equal':[{'op','id','field','value'}]}
    graph={}
    for index,raw in enumerate(steps):
        if type(raw) is not dict:raise ContractError('invalid_request')
        step=dict(raw);sid=step.pop('step_id',str(index+1));needs=step.pop('depends_on',[])
        if type(sid) is not str or not re.fullmatch(r'[A-Za-z0-9_-]{1,32}',sid) or sid in graph:raise ContractError('invalid_request')
        if type(needs) is not list or len(needs)>3 or any(type(x) is not str for x in needs) or len(set(needs))!=len(needs):raise ContractError('invalid_request')
        op=step.get('op')
        if type(op) is not str or op in fields and set(step) not in fields[op]:raise ContractError('invalid_request')
        refs=set()
        for key in ('left','right','value','collection','values'):
            v=step.get(key);items=v if key=='values' and type(v) is list else [v]
            for item in items:
                if type(item) is dict and 'ref' in item:
                    if set(item)!={'ref'} or type(item['ref']) is not str:raise ContractError('invalid_request')
                    refs.add(item['ref'])
        graph[sid]=(step,set(needs)|refs)
    if any(sid in deps or not deps<=graph.keys() for sid,(_,deps) in graph.items()):raise ContractError('invalid_request')
    ordered=[];done=set()
    while len(done)<len(graph):
        ready=[sid for sid,(_,deps) in graph.items() if sid not in done and deps<=done]
        if not ready:raise ContractError('invalid_request')
        for sid in ready:
            step,deps=graph[sid];ordered.append((sid,step,tuple(sorted(deps))));done.add(sid)
    return ordered
