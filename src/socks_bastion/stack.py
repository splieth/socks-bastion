import os
from collections.abc import Callable
from pathlib import Path

from pulumi import automation as auto

PROJECT_NAME = "socks-bastion"
STACK_NAME = "bastion"


def state_dir() -> Path:
    return Path(os.environ.get("SOCKS_BASTION_HOME", Path.home() / ".socks-bastion"))


def workspace_options() -> auto.LocalWorkspaceOptions:
    backend = state_dir() / "state"
    backend.mkdir(parents=True, exist_ok=True)
    return auto.LocalWorkspaceOptions(
        project_settings=auto.ProjectSettings(
            name=PROJECT_NAME,
            runtime="python",
            backend=auto.ProjectBackend(url=f"file://{backend}"),
        ),
        secrets_provider="passphrase",
        env_vars={"PULUMI_CONFIG_PASSPHRASE": ""},
    )


def create_stack(program: Callable[[], None]) -> auto.Stack:
    return auto.create_or_select_stack(
        stack_name=STACK_NAME,
        project_name=PROJECT_NAME,
        program=program,
        opts=workspace_options(),
    )


def provision(stack: auto.Stack) -> str:
    stack.refresh(on_output=print)
    result = stack.up(on_output=print)
    return result.outputs["ipv4"].value


def destroy(stack: auto.Stack) -> None:
    stack.refresh(on_output=print)
    stack.destroy(on_output=print)
