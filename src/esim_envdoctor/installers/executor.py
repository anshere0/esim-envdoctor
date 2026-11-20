"""Installation and upgrade state machine execution engine."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any

from esim_envdoctor.domain.enums import OpState
from esim_envdoctor.domain.interfaces import ICommandRunner
from esim_envdoctor.domain.models import CommandResult, InstallPlan, OperationResult, ToolSpec
from esim_envdoctor.installers.verifier import EnvironmentVerifier
from esim_envdoctor.persistence.action_log import ActionLogger

VALID_TRANSITIONS: dict[OpState, set[OpState]] = {
    OpState.CREATED: {OpState.PREFLIGHT, OpState.CANCELLED},
    OpState.PREFLIGHT: {
        OpState.AWAITING_APPROVAL,
        OpState.NO_OP,
        OpState.REFUSED,
        OpState.FAILED,
        OpState.CANCELLED,
    },
    OpState.AWAITING_APPROVAL: {OpState.RUNNING, OpState.CANCELLED, OpState.REFUSED},
    OpState.RUNNING: {OpState.VERIFYING, OpState.FAILED, OpState.CANCELLED},
    OpState.VERIFYING: {OpState.SUCCEEDED, OpState.PARTIAL, OpState.FAILED},
    OpState.SUCCEEDED: set(),
    OpState.PARTIAL: set(),
    OpState.FAILED: set(),
    OpState.CANCELLED: set(),
    OpState.REFUSED: set(),
    OpState.NO_OP: set(),
}


class InstallationExecutor:
    """Executes mutation plans with state tracking, live streaming, and verification."""

    def __init__(
        self,
        command_runner: ICommandRunner,
        verifier: EnvironmentVerifier,
        logger: ActionLogger | None = None,
        tool_specs: dict[str, ToolSpec] | None = None,
    ) -> None:
        self._runner = command_runner
        self._verifier = verifier
        self._logger = logger or ActionLogger()
        self._tools_map = tool_specs or {}

    def execute(
        self,
        plan: InstallPlan,
        on_output_line: Callable[[str], None] | None = None,
    ) -> OperationResult:
        """Execute plan through state machine with guaranteed verification."""
        transitions: list[dict[str, str]] = []
        state = OpState.CREATED
        self._record_transition(transitions, plan.plan_id, None, state)

        if plan.status == "NO_OP":
            state = self._advance(transitions, plan.plan_id, state, OpState.PREFLIGHT)
            state = self._advance(transitions, plan.plan_id, state, OpState.NO_OP)
            res = self._build_result(plan, state, transitions, [], {}, "Operation NO_OP.")
            self._logger.log_result(res)
            return res

        if plan.status == "REFUSED":
            state = self._advance(transitions, plan.plan_id, state, OpState.PREFLIGHT)
            state = self._advance(transitions, plan.plan_id, state, OpState.REFUSED)
            summary = plan.refusal_reason or "Operation REFUSED by preflight."
            res = self._build_result(plan, state, transitions, [], {}, summary)
            self._logger.log_result(res)
            return res

        try:
            state = self._advance(transitions, plan.plan_id, state, OpState.PREFLIGHT)
            state = self._advance(transitions, plan.plan_id, state, OpState.AWAITING_APPROVAL)
            state = self._advance(transitions, plan.plan_id, state, OpState.RUNNING)

            cmd_results, failed_cmd = self._run_commands(plan, on_output_line)
            if failed_cmd:
                state = self._advance(transitions, plan.plan_id, state, OpState.FAILED)
                summary = (
                    f"Command failed with return code {failed_cmd.returncode}: {failed_cmd.argv}"
                )
                res = self._build_result(plan, state, transitions, cmd_results, {}, summary)
                self._logger.log_result(res)
                return res

            state = self._advance(transitions, plan.plan_id, state, OpState.VERIFYING)
            spec = self._tools_map.get(plan.tool_id)
            if not spec:
                state = self._advance(transitions, plan.plan_id, state, OpState.PARTIAL)
                res = self._build_result(
                    plan, state, transitions, cmd_results, {}, "Tool spec missing for verification."
                )
                self._logger.log_result(res)
                return res

            verified, v_dict = self._verifier.verify(spec)
            final_state = OpState.SUCCEEDED if verified else OpState.PARTIAL
            state = self._advance(transitions, plan.plan_id, state, final_state)
            summary = (
                "Operation completed and verified successfully."
                if verified
                else "Command succeeded but post-verification failed."
            )
            res = self._build_result(plan, state, transitions, cmd_results, v_dict, summary)
            self._logger.log_result(res)
            return res

        except KeyboardInterrupt:
            state = self._advance(transitions, plan.plan_id, state, OpState.CANCELLED)
            res = self._build_result(
                plan, state, transitions, [], {}, "Operation cancelled by user."
            )
            self._logger.log_result(res)
            return res

    def _run_commands(
        self,
        plan: InstallPlan,
        on_output_line: Callable[[str], None] | None,
    ) -> tuple[list[CommandResult], CommandResult | None]:
        """Execute commands passing DEBIAN_FRONTEND=noninteractive."""
        cmd_results: list[CommandResult] = []
        env_overlay = {"DEBIAN_FRONTEND": "noninteractive"}

        for cmd_tuple in plan.commands:
            argv = list(cmd_tuple)
            res = self._runner.run(argv, env=env_overlay, timeout=600.0)
            cmd_results.append(res)

            if on_output_line:
                for line in (res.stdout + res.stderr).splitlines():
                    on_output_line(line)

            if res.returncode != 0:
                return cmd_results, res

        return cmd_results, None

    def _advance(
        self,
        transitions: list[dict[str, str]],
        plan_id: str,
        current: OpState,
        next_state: OpState,
    ) -> OpState:
        """Validate and advance to the next state."""
        allowed = VALID_TRANSITIONS.get(current, set())
        if next_state not in allowed:
            raise ValueError(f"Invalid state transition from {current} to {next_state}")
        self._record_transition(transitions, plan_id, current, next_state)
        return next_state

    def _record_transition(
        self,
        transitions: list[dict[str, str]],
        plan_id: str,
        from_state: OpState | None,
        to_state: OpState,
    ) -> None:
        now_iso = datetime.now(timezone.utc).isoformat()
        transitions.append({"state": to_state.value, "at": now_iso})
        if from_state is not None:
            self._logger.log_transition(plan_id, from_state.value, to_state.value)

    def _build_result(
        self,
        plan: InstallPlan,
        state: OpState,
        transitions: list[dict[str, str]],
        cmd_results: list[CommandResult],
        verification: dict[str, Any],
        summary: str,
    ) -> OperationResult:
        now_iso = datetime.now(timezone.utc).isoformat()
        return OperationResult(
            plan_id=plan.plan_id,
            final_state=state,
            transitions=tuple(transitions),
            command_results=tuple(cmd_results),
            verification=verification,
            summary=summary,
            finished_at=now_iso,
        )
