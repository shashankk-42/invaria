from pathlib import Path

import pytest
from invaria.network.examiner import examine, safe_parse, verify_report

FIXTURES = Path(__file__).parents[1] / "fixtures" / "network"


def scan_fixture(name):
    xml = (FIXTURES / name).read_bytes()
    return examine(xml, "a" * 64, "sample.pkt", 1024, "efe407c41227d097f9469ed941f71371e7314074")


def test_network_inventory_explicit_findings_and_secret_redaction():
    report = scan_fixture("router-vulnerable.xml")
    assert [finding["rule_id"] for finding in report["findings"]] == ["NET001", "NET002", "NET003"]
    assert report["artifact"]["packet_tracer_version"] == "9.0.0.0810"
    assert report["coverage"]["devices"] == 3
    assert report["coverage"]["unsupported_devices"] == 1
    assert report["coverage"]["startup_configs_available"] == 1
    assert report["coverage"]["unresolved_links"] == 1
    assert report["network"]["devices"][0]["interfaces"][0]["subnet"] == "10.1.0.0/24"
    serialized = repr(report)
    assert "StartupHashCanary-33" not in serialized
    for canary in ("ClearTextCanary-91", "EncryptedCanary-12", "CommunityCanary-55"):
        assert canary not in serialized
    assert all("[REDACTED]" in finding["evidence"][0]["snippet"] for finding in report["findings"] if finding["rule_id"] in {"NET002", "NET003"})


def test_network_fixed_configuration_has_no_findings_and_still_has_inventory():
    report = scan_fixture("router-fixed.xml")
    assert report["findings"] == []
    assert report["network"]["devices"][0]["interfaces"] == []
    assert report["coverage"]["configs_available"] == 1
    assert report["summary"]["total"] == 0


def test_packet_tracer_save_ref_cable_links_resolve_to_stable_devices():
    xml = b"""<PACKETTRACER5><VERSION>8.2.2</VERSION><NETWORK><DEVICES>
      <DEVICE><SAVE_REF_ID>save-ref-id:router-1</SAVE_REF_ID><ENGINE><TYPE model='ISR4331'>Router</TYPE><NAME>R-EDGE</NAME></ENGINE></DEVICE>
      <DEVICE><SAVE_REF_ID>save-ref-id:switch-1</SAVE_REF_ID><ENGINE><TYPE model='2960'>Switch</TYPE><NAME>SW-CORE</NAME></ENGINE></DEVICE>
      </DEVICES><LINKS><LINK><TYPE>eCopper</TYPE><CABLE><FROM>save-ref-id:router-1</FROM><PORT>GigabitEthernet0/0</PORT><TO>save-ref-id:switch-1</TO><PORT>GigabitEthernet0/1</PORT></CABLE></LINK></LINKS></NETWORK></PACKETTRACER5>"""
    report = examine(xml, "a" * 64, "sample.pkt", len(xml), "efe407c41227d097f9469ed941f71371e7314074")
    assert report["coverage"]["resolved_links"] == 1
    assert report["coverage"]["unresolved_links"] == 0
    assert report["network"]["links"][0]["endpoints"] == ["device-0001", "device-0002"]
    assert report["network"]["links"][0]["endpoint_ports"] == ["GigabitEthernet0/0", "GigabitEthernet0/1"]
    assert {edge["kind"] for edge in report["graph"]["edges"]} == {"physically_connected"}


def test_packet_tracer_logical_layout_positions_are_bounded_and_use_direct_workspace_xy():
    xml = b"""<PACKETTRACER5><NETWORK><DEVICES>
      <DEVICE><ENGINE><TYPE>Router</TYPE><NAME>R-EDGE</NAME></ENGINE><WORKSPACE>
        <X>120.5</X><Y>-25</Y><X_PN>900</X_PN><Y_PN>800</Y_PN><PHYSICAL><X>5000</X><Y>6000</Y></PHYSICAL>
      </WORKSPACE></DEVICE>
      <DEVICE><ENGINE><TYPE>Switch</TYPE><NAME>SW-CORE</NAME></ENGINE><WORKSPACE><X>NaN</X><Y>3</Y></WORKSPACE></DEVICE>
      <DEVICE><ENGINE><TYPE>Server</TYPE><NAME>SRV-FINANCE</NAME></ENGINE><WORKSPACE><X>100001</X><Y>4</Y></WORKSPACE></DEVICE>
      <DEVICE><ENGINE><TYPE>PC</TYPE><NAME>PC-GUEST</NAME></ENGINE><WORKSPACE><X>17</X><Y>19</Y></WORKSPACE></DEVICE>
      <DEVICE><ENGINE><TYPE>Router</TYPE><NAME>R-BACKUP</NAME></ENGINE><WORKSPACE><X>nope</X><Y>2</Y></WORKSPACE></DEVICE>
    </DEVICES></NETWORK></PACKETTRACER5>"""
    report = examine(xml, "a" * 64, "layout.pkt", len(xml), "efe407c41227d097f9469ed941f71371e7314074")
    devices = {device["name"]: device for device in report["network"]["devices"]}
    assert devices["R-EDGE"]["position"] == {"x": 120.5, "y": -25.0}
    assert "position" not in devices["SW-CORE"]
    assert "position" not in devices["SRV-FINANCE"]
    assert devices["PC-GUEST"]["position"] == {"x": 17.0, "y": 19.0}
    assert "position" not in devices["R-BACKUP"]


def test_network_evidence_verifier_rejects_fabricated_or_cross_artifact_references():
    report = scan_fixture("router-vulnerable.xml")
    assert verify_report(report, "a" * 64)
    report["findings"][0]["evidence"][0]["snippet"] += "\n permit any"
    assert not verify_report(report, "a" * 64)
    report = scan_fixture("router-vulnerable.xml")
    assert not verify_report(report, "b" * 64)


def test_rejects_xml_entity_declarations_and_wrong_root():
    with pytest.raises(ValueError, match="entity"):
        safe_parse(b'<!DOCTYPE x [<!ENTITY y "secret">]><x>&y;</x>')
    with pytest.raises(ValueError, match="saved Packet Tracer"):
        safe_parse(b"<root />")


def test_rejects_malformed_xml_and_excessive_depth():
    with pytest.raises(ValueError, match="malformed"):
        safe_parse(b"<PACKETTRACER5>")
    deep = (b"<a>" * 66) + b"x" + (b"</a>" * 66)
    with pytest.raises(ValueError, match="safety limits"):
        safe_parse(deep)


def test_pinned_decoder_synthetic_round_trip_only(tmp_path):
    try:
        from invaria.network.pka2xml import decrypt_pka, encrypt_pka
    except Exception as exc:
        pytest.skip(f"Pinned decoder native library is not built: {type(exc).__name__}")
    xml = (FIXTURES / "router-vulnerable.xml").read_bytes()
    encoded = encrypt_pka(xml)
    assert decrypt_pka(encoded) == xml
    from invaria.network.worker import analyze_file

    artifact = tmp_path / "synthetic.pkt"
    artifact.write_bytes(encoded)
    report = analyze_file(artifact, "synthetic.pkt")
    assert report["artifact"]["decoder_commit"] == "efe407c41227d097f9469ed941f71371e7314074"
    assert [finding["rule_id"] for finding in report["findings"]] == ["NET001", "NET002", "NET003"]


def test_pinned_decoder_rejects_declared_length_bomb():
    try:
        from invaria.network.pka2xml import _PKA_IV, _PKA_KEY, PkaError, Twofish, _eax_encrypt, decrypt_pka
    except Exception as exc:
        pytest.skip(f"Pinned decoder native library is not built: {type(exc).__name__}")
    import zlib

    plain = b"<PACKETTRACER5>" + b"x" * 250_000 + b"</PACKETTRACER5>"
    stage3 = (1).to_bytes(4, "big") + zlib.compress(plain)
    size = len(stage3)
    stage2 = bytes(stage3[i] ^ ((size - i) & 0xFF) for i in range(size))
    stage1 = _eax_encrypt(Twofish(_PKA_KEY), _PKA_IV, stage2)
    size = len(stage1)
    encoded = bytearray(size)
    for index, value in enumerate(stage1):
        encoded[size - 1 - index] = value ^ ((size - index * size) & 0xFF)
    with pytest.raises(PkaError, match="declared size"):
        decrypt_pka(bytes(encoded))
