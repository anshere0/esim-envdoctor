"""Installation and upgrade planning engine."""

from __future__ import annotations

import re
import uuid

from esim_envdoctor.discovery.scanner import ToolScanner
from esim_envdoctor.domain.enums import Presence
from esim_envdoctor.domain.models import InstallPlan, ToolDetection, ToolSpec
from esim_envdoctor.installers.adapters.base import IPackageManagerAdapter
from esim_envdoctor.platform.host import HostInfo

SAFE_PKG_REGEX = re.compile(r"^[a-z0-9][a-z0-9+.-]*$")


class InstallationPlanner:
    """Creates preflight-checked, declarative mutation plans."""

    def __init__(
        self,
        tools: list[ToolSpec],
        adapter: IPackageManagerAdapter,
        scanner: ToolScanner,
        host: HostInfo,
    ) -> None:
        self._tools_map: dict[str, ToolSpec] = {t.id: t for t in tools}
        self._adapter = adapter
        self._scanner = scanner
        self._host = host

    def create_plan(
        self,
        action: str,
        tool_id: str,
        force: bool = False,
    ) -> InstallPlan:
        """Create an InstallPlan verifying all preflight rules."""
        plan_id = str(uuid.uuid4())
        if action not in ("install", "upgrade"):
            return self._refused(plan_id, action, tool_id, f"Unsupported action: '{action}'")

        spec = self._tools_map.get(tool_id)
        if not spec:
            return self._refused(
                plan_id, action, tool_id, f"Tool '{tool_id}' not found in tool catalog."
            )

        # Platform check: only Linux supported for apt
        if self._host.os != "linux":
            reason = (
                f"Automated installation via apt is only supported on Linux. "
                f"Current host OS is '{self._host.os}' (Windows is detect-only)."
            )
            return self._refused(plan_id, action, tool_id, reason)

        pkg = spec.apt_package
        if not pkg:
            reason = f"Tool '{tool_id}' does not declare an apt_package in catalog."
            return self._refused(plan_id, action, tool_id, reason)

        if not SAFE_PKG_REGEX.match(pkg):
            return self._refused(
                plan_id, action, tool_id, f"Invalid package name in catalog: '{pkg}'"
            )

        if not spec.auto_install_allowed:
            reason = (
                f"Auto-install is disabled for tool '{tool_id}' (auto_install_allowed=false). "
                f"Please install it manually per {spec.docs_url or 'documentation'}."
            )
            return self._refused(plan_id, action, tool_id, reason)

        if not self._adapter.is_available():
            return self._refused(
                plan_id, action, tool_id, "Package manager 'apt' is not available on host."
            )

        return self._plan_for_package(plan_id, action, spec, pkg, force)

    def _check_early_plan(
        self,
        plan_id: str,
        action: str,
        spec: ToolSpec,
        pkg: str,
        force: bool,
        installed_ver: str | None,
        candidate_ver: str,
        detection: ToolDetection,
    ) -> InstallPlan | None:
        """Return early NO_OP or REFUSED plan if state is satisfied or invalid."""
        if action == "install" and detection.presence == Presence.FOUND and not force:
            return InstallPlan(
                plan_id=plan_id,
                action=action,
                tool_id=spec.id,
                package=pkg,
                current_version=detection.parsed_version or installed_ver,
                candidate_version=candidate_ver,
                status="NO_OP",
                warnings=(
                    f"Tool '{spec.id}' is already installed ({detection.parsed_version}). "
                    "Use --force to reinstall.",
                ),
            )
        if action == "upgrade":
            if detection.presence != Presence.FOUND:
                msg = f"Tool '{spec.id}' is not installed. Use 'install' instead."
                return self._refused(plan_id, action, spec.id, msg)
            if installed_ver and installed_ver == candidate_ver and not force:
                return InstallPlan(
                    plan_id=plan_id,
                    action=action,
                    tool_id=spec.id,
                    package=pkg,
                    current_version=detection.parsed_version or installed_ver,
                    candidate_version=candidate_ver,
                    status="NO_OP",
                    warnings=(
                        f"Tool '{spec.id}' is already at latest "
                        f"candidate version ({candidate_ver}).",
                    ),
                )
        return None

    def _plan_for_package(
        self,
        plan_id: str,
        action: str,
        spec: ToolSpec,
        pkg: str,
        force: bool,
    ) -> InstallPlan:
        """Build plan after initial validation passes."""
        installed_ver, candidate_ver = self._adapter.get_package_policy(pkg)
        if not candidate_ver:
            reason = (
                f"Candidate package version for '{pkg}' is (none) or not found in repositories."
            )
            return self._refused(plan_id, action, spec.id, reason)

        detection: ToolDetection = self._scanner.scan_tool(spec)
        early = self._check_early_plan(
            plan_id, action, spec, pkg, force, installed_ver, candidate_ver, detection
        )
        if early is not None:
            return early

        requires_elevation = not self._adapter.is_root()
        if action == "install":
            cmd = self._adapter.build_install_command(pkg, elevate=requires_elevation)
        else:
            cmd = self._adapter.build_upgrade_command(pkg, elevate=requires_elevation)

        warnings_list: list[str] = []
        if requires_elevation:
            warnings_list.append("Requires sudo / root elevation.")

        expected = [f"Package '{pkg}' will be {action}ed to candidate version {candidate_ver}"]

        return InstallPlan(
            plan_id=plan_id,
            action=action,
            tool_id=spec.id,
            backend="apt",
            package=pkg,
            current_version=detection.parsed_version or installed_ver,
            candidate_version=candidate_ver,
            commands=(tuple(cmd),),
            requires_elevation=requires_elevation,
            warnings=tuple(warnings_list),
            expected_changes=tuple(expected),
            status="READY",
            refusal_reason=None,
        )

    def _refused(self, plan_id: str, action: str, tool_id: str, reason: str) -> InstallPlan:
        return InstallPlan(
            plan_id=plan_id,
            action=action,
            tool_id=tool_id,
            status="REFUSED",
            refusal_reason=reason,
        )
