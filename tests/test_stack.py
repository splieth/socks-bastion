from socks_bastion import stack


def test_workspace_options(tmp_path, monkeypatch):
    monkeypatch.setenv("SOCKS_BASTION_HOME", str(tmp_path))
    opts = stack.workspace_options()
    assert opts.project_settings.backend.url == f"file://{tmp_path}/state"
    assert opts.env_vars["PULUMI_CONFIG_PASSPHRASE"] == ""
    assert opts.secrets_provider == "passphrase"
    assert (tmp_path / "state").is_dir()
