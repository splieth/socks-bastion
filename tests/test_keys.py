from socks_bastion import keys


def test_generate_keypair(tmp_path):
    private_path, public_key = keys.generate_keypair(tmp_path)
    assert public_key.startswith("ssh-ed25519 ")
    assert public_key.endswith(" socks-bastion")
    assert private_path.stat().st_mode & 0o777 == 0o600
    assert "BEGIN OPENSSH PRIVATE KEY" in private_path.read_text()


def test_keypairs_are_unique(tmp_path):
    a = tmp_path / "a"
    b = tmp_path / "b"
    a.mkdir()
    b.mkdir()
    _, pub_a = keys.generate_keypair(a)
    _, pub_b = keys.generate_keypair(b)
    assert pub_a != pub_b
