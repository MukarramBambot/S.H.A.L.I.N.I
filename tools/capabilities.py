"""Static opt-in capabilities; existing authority, Windows handles and journal.

No executable/plugin loading. Class E native filesystem calls stay owned by the
existing Core worker; cancellation fences publication, never kills a thread.
"""
from dataclasses import asdict
from types import MappingProxyType
from hashlib import sha256
from brain.contracts import ContractError, ToolCall
from brain.contracts.tools import ToolSpec
from brain.contracts.memory import require_memory_admission
from tools.strict_write import WriteContext, prepare_request, _writer, WriteRejected, _filesystem_error

_SPECS=(ToolSpec('read_text_file',('path',),'read'),ToolSpec('file_metadata',('path',),'read'),
        ToolSpec('write_text_file',('path','content'),'write'),
        ToolSpec('list_directory',('path',),'read'), ToolSpec('create_directory',('path',),'write'),
        ToolSpec('run_approved_program',('program',),'read'))

class CapabilityRegistry:
    def __init__(self, specs=_SPECS, *, enabled=None, program=None):
        from tools.programs import HostnameProgram
        if program is not None and type(program) is not HostnameProgram:
            raise ContractError('program_identity_invalid')
        self._program=program
        entries={}
        for spec in specs:
            if type(spec) is not ToolSpec or spec not in _SPECS or spec.name in entries:raise ContractError('invalid_tool_arguments')
            entries[spec.name]=spec
        allowed=frozenset((name for name in entries if name!='run_approved_program' or program is not None)
                          if enabled is None else enabled)
        if 'run_approved_program' in allowed and program is None:raise ContractError('tool_not_authorized')
        if not allowed<=entries.keys():raise ContractError('tool_not_authorized')
        self._entries=MappingProxyType(entries);self._enabled=allowed
    def lookup(self,name):
        if type(name) is not str or name not in self._enabled:raise ContractError('tool_not_authorized')
        return self._entries[name]
    def discover(self,core,request):
        require_memory_admission(request);core._check(request)
        return tuple(asdict(self._entries[x]) for x in sorted(self._enabled))
    def execute(self,core,request,name,arguments):
        require_memory_admission(request);core._check(request);core.model._check(request)
        spec=self.lookup(name)
        if type(arguments) is not dict or set(arguments)!=set(spec.arguments) or any(type(x) is not str for x in arguments.values()):
            raise ContractError('invalid_tool_arguments')
        arguments=dict(arguments)
        def check_registry():
            self.lookup(name)
            if getattr(core,'capabilities',None) is not self:raise ContractError('tool_not_authorized')
        permission=core.permissions
        if name=='run_approved_program':
            from tools.programs import execute_hostname
            if arguments['program']!='hostname' or self._program is None:raise ContractError('tool_not_authorized')
            policy=self._program
            return execute_hostname(core,request,policy,
                lambda:self._program is policy and name in self._enabled and getattr(core,'capabilities',None) is self)
        if spec.effect=='write':
            def check_mutation():
                core._check(request);core.model._check(request);check_registry()
            result=permission.authorize_and_execute(ToolCall(name,arguments),request,check_active=check_mutation)
            if result.status!='verified':raise ContractError(result.error.code if result.error else 'tool_execution_failed')
            # strict writer independently checked bytes before reporting COMMITTED.
            return ({'effect':'verified','type':'directory'} if name == 'create_directory' else
                    {'effect':'verified','sha256':sha256(arguments['content'].encode()).hexdigest()})
        root,confirm=permission.root,permission.confirm
        if not callable(confirm):raise ContractError('authorization_required')
        expires=min(request.deadline,core.clock.now()+60)
        def check():
            core._check(request);core.model._check(request);check_registry()
            if permission.root!=root or permission.confirm is not confirm or core.clock.now()>=expires:
                raise ContractError('authorization_required')
        context=WriteContext(root,request.metadata.request_id,request.metadata.user_id,request.cancellation.event,permission.scope_current)
        try:
            root_listing = name == 'list_directory' and arguments['path'] == '.'
            target=prepare_request({'path':'directory-listing-anchor' if root_listing else arguments['path'],'content':''},context).target
            if root_listing:target=target.parent
            writer=_writer()
            observed = writer.directory_snapshot(target) if name == 'list_directory' else None
            check()
            if confirm(name,{'target':str(target),'effect':'read','request_id':request.metadata.request_id,
                             'session':request.metadata.session_id},request.metadata.user_id) is not True:
                raise ContractError('authorization_required')
            check()
            if name == 'list_directory':return writer.list_directory(target, observed, check)
            before=writer.snapshot(target)
            if before[1] is None:raise ContractError('file_not_found')
            text=writer.read_text(target)
            after=writer.snapshot(target);check()
            if before!=after:raise ContractError('stale_target')
            if len(text.encode('utf-8'))>4096:raise ContractError('output_limit')
            return ({'text':text,'sha256':sha256(text.encode()).hexdigest()} if name=='read_text_file'
                    else {'bytes':len(text.encode()),'sha256':sha256(text.encode()).hexdigest()})
        except WriteRejected as exc:raise ContractError(exc.category) from exc
        except UnicodeError as exc:raise ContractError('invalid_encoding') from exc
        except OSError as exc:raise ContractError(_filesystem_error(exc, directory=name == 'list_directory')) from exc
