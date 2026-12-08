"""Extract and examine a decoded Packet Tracer saved network."""

from __future__ import annotations

import hashlib
import ipaddress
import math
import re
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict

from ..algorithm import decision_record
from ..models import Finding

MAX_XML_BYTES = 64 * 1024 * 1024
MAX_XML_ELEMENTS = 300_000
MAX_XML_DEPTH = 64
MAX_DEVICES = 500
MAX_LINKS = 2_000
MAX_CONFIG_BYTES = 1_000_000
MAX_WORKSPACE_COORDINATE = 100_000
SUPPORTED_CLASSES = {"router", "switch", "multilayer switch", "pc", "server", "laptop", "access point", "wireless router", "wireless access point"}


def local(tag):
    return tag.rsplit("}", 1)[-1].upper()


def text_of(element):
    return " ".join((element.text or "").strip().split())


def descendants(element, name):
    return [item for item in element.iter() if local(item.tag) == name]


def first_text(element, name):
    return next((text_of(item) for item in element.iter() if local(item.tag) == name and text_of(item)), "")


def safe_parse(xml_bytes):
    if len(xml_bytes) > MAX_XML_BYTES:
        raise ValueError("Decoded XML exceeds the 64 MiB limit.")
    if b"\x00" in xml_bytes:
        raise ValueError("Decoded XML must use a supported ASCII-compatible encoding.")
    upper = xml_bytes.upper()
    if b"<!DOCTYPE" in upper or b"<!ENTITY" in upper:
        raise ValueError("XML document type and entity declarations are not supported.")
    depth = elements = 0
    try:
        parser = ET.iterparse(__import__("io").BytesIO(xml_bytes), events=("start", "end"))
        for event, _ in parser:
            if event == "start":
                depth += 1
                elements += 1
                if depth > MAX_XML_DEPTH or elements > MAX_XML_ELEMENTS:
                    raise ValueError("Decoded XML exceeds structural safety limits.")
            else:
                depth -= 1
        root = parser.root
    except ET.ParseError as exc:
        raise ValueError("Decoded Packet Tracer XML is malformed.") from exc
    if not any(local(node.tag) == "PACKETTRACER5" for node in root.iter()):
        raise ValueError("Decoded file does not contain a saved Packet Tracer network.")
    return root


_REDACTORS = [
    re.compile(r"(?i)(\b(?:username\s+\S+\s+)?password\s+)(\d+\s+)?\S+"),
    re.compile(r"(?i)(\b(?:enable\s+)?secret\s+)(\d+\s+)?\S+"),
    re.compile(r"(?i)(\bsnmp-server\s+community\s+)\S+(.*)"),
    re.compile(r"(?i)(\bkey-string\s+)\S+"),
    re.compile(r"(?i)(\bauthentication-key\s+)\S+"),
    re.compile(r"(?i)(\b(?:tacacs-server|radius-server)\s+key\s+)(\d+\s+)?\S+"),
    re.compile(r"(?i)(\bcrypto\s+isakmp\s+key\s+)\S+(\s+address\s+\S+)?"),
]


def redact_line(line):
    result = line
    for index, pattern in enumerate(_REDACTORS):
        if index == 2:
            result = pattern.sub(lambda m: m.group(1) + "[REDACTED]" + m.group(2), result)
        elif index in {0, 1, 5}:
            result = pattern.sub(lambda m: m.group(1) + (m.group(2) or "") + "[REDACTED]", result)
        elif index == 6:
            result = pattern.sub(lambda m: m.group(1) + "[REDACTED]" + (m.group(2) or ""), result)
        else:
            result = pattern.sub(lambda m: m.group(1) + "[REDACTED]", result)
    return result


def normalize_config(device, display_name, config_tag="RUNNING_CONFIG"):
    running = next((node for node in device.iter() if local(node.tag) == config_tag), None)
    if running is None:
        return [], False
    raw = [(node.text or "").rstrip() for node in running.iter() if local(node.tag) == "LINE"]
    raw = [line for line in raw if line.strip()]
    if len("\n".join(raw).encode("utf-8")) > MAX_CONFIG_BYTES:
        raise ValueError(f"Configuration for {display_name} exceeds 1 MiB.")
    return [redact_line(line) for line in raw], True


def logical_workspace_position(device):
    workspace = next((node for node in device.iter() if local(node.tag) == "WORKSPACE"), None)
    if workspace is None:
        return None
    x_node = next((node for node in list(workspace) if local(node.tag) == "X"), None)
    y_node = next((node for node in list(workspace) if local(node.tag) == "Y"), None)
    if x_node is None or y_node is None:
        return None
    try:
        x, y = float(text_of(x_node)), float(text_of(y_node))
    except ValueError:
        return None
    if not all(math.isfinite(value) and abs(value) <= MAX_WORKSPACE_COORDINATE for value in (x, y)):
        return None
    return {"x": x, "y": y}


def link_endpoint_ports(element):
    ports = [None, None]
    endpoint = None
    for node in element.iter():
        tag = local(node.tag)
        if tag in {"FROM", "ENDPOINT1"}:
            endpoint = 0
        elif tag in {"TO", "ENDPOINT2"}:
            endpoint = 1
        elif tag == "PORT" and endpoint is not None and ports[endpoint] is None:
            value = text_of(node)
            ports[endpoint] = value[:120] if value else None
    return ports


def make_finding(rule, title, summary, remediation, evidence, assumptions, device, severity="medium"):
    finding = {
        "id": f"{rule}-{device['id']}", "rule_id": rule, "title": title,
        "category": "configuration", "severity": severity, "confidence": 0.92,
        "route": device["name"], "summary": summary,
        "impact": "The saved Packet Tracer configuration explicitly enables this behavior. This does not establish operational exposure or reachability.",
        "remediation": remediation, "assumptions": assumptions, "attack_path": [],
        "evidence": evidence, "references": [], "verification": "network-snapshot-verified",
        "review_status": "open", "review_note": "", "review_revision": 0,
        "algorithm": None,
    }
    candidate = Finding.model_validate(finding)
    candidate.algorithm = decision_record(candidate, uncertainties=assumptions, risk_signals=[rule])
    return candidate.model_dump()


def explicit_cleartext_credential(line):
    if re.match(r"\s*(?:username\s+\S+|enable)\s+secret\s+0\b", line, re.I):
        return True
    if re.match(r"\s*username\s+\S+\s+password\s+", line, re.I):
        match = re.match(r"\s*username\s+\S+\s+password\s+(?:(\d+)\s+)?\S+", line, re.I)
        return bool(match and (match.group(1) is None or match.group(1) == "0"))
    if re.match(r"\s*enable\s+password\s+", line, re.I):
        match = re.match(r"\s*enable\s+password\s+(?:(\d+)\s+)?\S+", line, re.I)
        return bool(match and (match.group(1) is None or match.group(1) == "0"))
    return False


def examine(xml_bytes, artifact_sha256, filename, artifact_size, decoder_commit):
    root = safe_parse(xml_bytes)
    version = first_text(root, "VERSION")
    devices_container = next((node for node in root.iter() if local(node.tag) == "DEVICES"), None)
    xml_devices = descendants(devices_container, "DEVICE") if devices_container is not None else []
    if len(xml_devices) > MAX_DEVICES:
        raise ValueError("Packet Tracer artifact contains more than 500 devices.")
    devices, findings = [], []
    ids_by_name = defaultdict(list)
    ids_by_source = defaultdict(list)
    rules_evaluated = Counter({"NET001": 0, "NET002": 0, "NET003": 0})
    rules_skipped = Counter()
    supported_count = 0
    graph_nodes, graph_edges = [], []
    vlans, subnets = {}, {}
    for index, element in enumerate(xml_devices, start=1):
        name = first_text(element, "NAME") or f"Unnamed device {index}"
        kind_element = next((node for node in element.iter() if local(node.tag) == "TYPE"), None)
        kind = text_of(kind_element) if kind_element is not None else "Unknown"
        model = kind_element.attrib.get("model", "") if kind_element is not None else ""
        device_id = f"device-{index:04d}"
        config, config_available = normalize_config(element, name)
        startup_config, startup_config_available = normalize_config(element, name, "STARTUP_CONFIG")
        interfaces, current_interface = [], None
        for line in config:
            match = re.match(r"^\s*interface\s+(.+)$", line, re.I)
            if match:
                current_interface = {"id": f"{device_id}-if-{len(interfaces) + 1:03d}", "name": match.group(1).strip(),
                                     "address": None, "subnet": None, "vlan": None, "shutdown": False}
                interfaces.append(current_interface)
                continue
            if current_interface is None:
                continue
            match = re.match(r"\s*ip address (\S+) (\S+)", line, re.I)
            if match:
                try:
                    interface = ipaddress.ip_interface(f"{match.group(1)}/{match.group(2)}")
                    current_interface["address"] = str(interface.ip)
                    current_interface["subnet"] = str(interface.network)
                    subnets.setdefault(str(interface.network), f"subnet-{len(subnets) + 1:04d}")
                except ValueError:
                    current_interface["address"] = match.group(1)
                    current_interface["subnet"] = "unresolved"
            match = re.match(r"\s*switchport access vlan (\d+)", line, re.I)
            if match:
                current_interface["vlan"] = int(match.group(1))
                vlans.setdefault((device_id, int(match.group(1))), f"vlan-{device_id}-{match.group(1)}")
            if re.match(r"\s*shutdown\s*$", line, re.I):
                current_interface["shutdown"] = True
        fields = {local(node.tag): text_of(node) for node in element.iter() if local(node.tag) in {"IP", "SUBNET", "GATEWAY"} and text_of(node)}
        source_id = next((node.attrib[key] for node in element.iter() for key in node.attrib if key.casefold() in {"id", "deviceid", "objectid", "save-ref-id", "saverefid", "save_ref_id"} and node.attrib[key]), "") or first_text(element, "SAVE_REF_ID") or first_text(element, "OBJECTID")
        normalized_kind = kind.casefold().replace("-pt", "").strip()
        device = {"id": device_id, "source_id": source_id[:120], "name": name[:120], "type": kind[:80], "model": model[:80],
                  "supported": normalized_kind in SUPPORTED_CLASSES, "config_available": config_available,
                  "config_complete": config_available, "config": config, "interfaces": interfaces,
                  "startup_config_available": startup_config_available, "startup_config": startup_config,
                  "address": fields.get("IP"), "subnet": fields.get("SUBNET"), "gateway": fields.get("GATEWAY"),
                  "management": {"telnet_explicitly_allowed": any(re.search(r"\btransport\s+input\s+(?:.*\b)?(?:telnet|all)\b", line, re.I) for line in config),
                                 "ssh_configured": any(re.match(r"\s*ip ssh version 2\b", line, re.I) for line in config)}}
        position = logical_workspace_position(element)
        if position is not None:
            device["position"] = position
        devices.append(device)
        ids_by_name[name].append(device_id)
        if source_id:
            ids_by_source[source_id].append(device_id)
        supported_count += int(device["supported"])
        graph_nodes.append({"id": device_id, "kind": "Device", "label": device["name"], "device_type": device["type"], "model": model})
        for interface in interfaces:
            graph_nodes.append({"id": interface["id"], "kind": "Interface", "label": interface["name"], "device_id": device_id})
            graph_edges.append({"source": device_id, "target": interface["id"], "kind": "contains"})
            if interface["subnet"] and interface["subnet"] != "unresolved":
                subnet_id = subnets[interface["subnet"]]
                if not any(node["id"] == subnet_id for node in graph_nodes):
                    graph_nodes.append({"id": subnet_id, "kind": "Subnet", "label": interface["subnet"]})
                graph_edges.append({"source": interface["id"], "target": subnet_id, "kind": "member_of"})
            if interface["vlan"] is not None:
                vlan_id = vlans[(device_id, interface["vlan"])]
                graph_nodes.append({"id": vlan_id, "kind": "VLAN", "label": f"VLAN {interface['vlan']}", "device_id": device_id})
                graph_edges.append({"source": interface["id"], "target": vlan_id, "kind": "member_of"})
        graph_nodes.append({"id": f"interface-{index:04d}-config", "kind": "Configuration", "label": "Running configuration", "device_id": device_id}) if config_available else None
        if config_available:
            graph_edges.append({"source": device_id, "target": f"interface-{index:04d}-config", "kind": "contains"})
        if startup_config_available:
            node_id = f"interface-{index:04d}-startup-config"
            graph_nodes.append({"id": node_id, "kind": "Configuration", "label": "Startup configuration", "device_id": device_id})
            graph_edges.append({"source": device_id, "target": node_id, "kind": "contains"})

        vty = []
        stanza = []
        in_vty = False
        for line_number, line in enumerate(config, start=1):
            if re.match(r"^line\s+vty\b", line, re.I):
                if in_vty and stanza:
                    vty.append(stanza)
                in_vty, stanza = True, [(line_number, line)]
            elif in_vty and line and not line[0].isspace() and not line.startswith("!"):
                vty.append(stanza)
                in_vty, stanza = False, []
            elif in_vty:
                stanza.append((line_number, line))
        if in_vty and stanza:
            vty.append(stanza)
        if config_available:
            rules_evaluated["NET001"] += 1
            for block in vty:
                transport = [(n, line) for n, line in block if re.match(r"\s*transport\s+input\b", line, re.I)]
                hit = next(((n, line) for n, line in transport if re.search(r"\btelnet\b|\ball\b", line, re.I)), None)
                if hit:
                    start_line, end_line = block[0][0], block[-1][0]
                    snippet = "\n".join(line for _, line in block)
                    findings.append(make_finding("NET001", "Telnet permitted on VTY lines",
                      f"{device['name']} explicitly permits Telnet for remote terminal lines.",
                      "Restrict VTY transport input to SSH and verify SSHv2 and management-plane access controls.",
                      [{"id": f"ev-NET001-{device_id}", "file": f"network/devices/{device_id}/running-config.txt", "line": start_line,
                        "end_line": end_line, "snippet": snippet, "kind": "network-config",
                        "artifact_sha256": artifact_sha256, "device_id": device_id, "config_type": "running",
                        "xml_locator": f"/PACKETTRACER5/NETWORK/DEVICES/DEVICE[{index}]", "normalized_text_sha256": hashlib.sha256("\n".join(config).encode()).hexdigest()}],
                      ["A saved configuration does not prove the device is reachable."], device))
                    break
            rules_evaluated["NET002"] += 1
            for line_number, raw_line in enumerate(config, start=1):
                if explicit_cleartext_credential(raw_line):
                    findings.append(make_finding("NET002", "Explicit cleartext credential",
                      f"{device['name']} stores a credential using an explicitly cleartext IOS command form.",
                      "Replace the cleartext credential with a supported secret form, rotate the exposed credential, and restrict access to saved artifacts.",
                      [{"id": f"ev-NET002-{device_id}-{line_number}", "file": f"network/devices/{device_id}/running-config.txt", "line": line_number,
                        "end_line": line_number, "snippet": raw_line, "kind": "network-config",
                        "artifact_sha256": artifact_sha256, "device_id": device_id, "config_type": "running",
                        "xml_locator": f"/PACKETTRACER5/NETWORK/DEVICES/DEVICE[{index}]", "normalized_text_sha256": hashlib.sha256("\n".join(config).encode()).hexdigest()}],
                      ["Credential value is redacted from evidence and reports."], device))
            rules_evaluated["NET003"] += 1
            for line_number, line in enumerate(config, start=1):
                if re.match(r"\s*snmp-server\s+community\s+\S+\s+rw(?:\s|$)", line, re.I):
                    findings.append(make_finding("NET003", "SNMP community has write access",
                      f"{device['name']} configures an SNMP community with write permission.",
                      "Prefer SNMPv3 with authenticated privacy, remove community-based write access, and restrict management sources.",
                      [{"id": f"ev-NET003-{device_id}-{line_number}", "file": f"network/devices/{device_id}/running-config.txt", "line": line_number,
                        "end_line": line_number, "snippet": line, "kind": "network-config",
                        "artifact_sha256": artifact_sha256, "device_id": device_id, "config_type": "running",
                        "xml_locator": f"/PACKETTRACER5/NETWORK/DEVICES/DEVICE[{index}]", "normalized_text_sha256": hashlib.sha256("\n".join(config).encode()).hexdigest()}],
                      ["SNMP community value is redacted from evidence and reports."], device))
        else:
            for rule in rules_evaluated:
                rules_skipped[rule] += 1

    xml_links = descendants(root, "LINK")
    if len(xml_links) > MAX_LINKS:
        raise ValueError("Packet Tracer artifact contains more than 2,000 links.")
    links, unresolved = [], 0
    for index, element in enumerate(xml_links, start=1):
        candidates = []
        for node in element.iter():
            value = text_of(node)
            if local(node.tag) in {"NAME", "DEVICE", "DEVICE_NAME", "DEVICEID", "DEVICE_ID", "OBJECTID", "SAVE_REF_ID", "FROM", "TO"} or any(k.casefold() in {"device", "deviceid", "device_id", "objectid", "id", "save-ref-id", "saverefid", "save_ref_id"} for k in node.attrib):
                value = value or next((v for k, v in node.attrib.items() if k.casefold() in {"device", "deviceid", "device_id", "objectid", "id", "save-ref-id", "saverefid", "save_ref_id"} and v), "")
                if value in ids_by_name and value not in candidates:
                    candidates.append(value)
                elif value in ids_by_source and value not in candidates:
                    candidates.append(value)
                elif value in {item["id"] for item in devices} and value not in candidates:
                    candidates.append(value)
        def resolve_device(value):
            if value in {device["id"] for device in devices}:
                return value
            by_source = ids_by_source.get(value, [])
            if len(by_source) == 1:
                return by_source[0]
            by_name = ids_by_name.get(value, [])
            return by_name[0] if len(by_name) == 1 else None

        resolved_endpoints = [resolve_device(value) for value in candidates]
        resolved = len(candidates) == 2 and len(resolved_endpoints) == 2 and all(resolved_endpoints) and len(set(resolved_endpoints)) == 2
        endpoints = resolved_endpoints if resolved else candidates[:2]
        link = {"id": f"link-{index:04d}", "kind": "physically_connected", "endpoints": endpoints, "resolved": resolved}
        endpoint_ports = link_endpoint_ports(element)
        if any(endpoint_ports):
            link["endpoint_ports"] = endpoint_ports
        links.append(link)
        if resolved:
            graph_edges.append({"source": resolved_endpoints[0], "target": resolved_endpoints[1], "kind": "physically_connected"})
        else:
            unresolved += 1

    return {
      "analysis_domain": "network", "schema_version": 1,
      "artifact": {"name": filename, "sha256": artifact_sha256, "size_bytes": artifact_size,
        "packet_tracer_version": version or "unknown", "decoder": "cisco-pka-to-xml",
        "decoder_commit": decoder_commit},
      "network": {"devices": devices, "links": links,
        "vlans": [{"id": vlan_id, "device_id": device_id, "number": number} for (device_id, number), vlan_id in vlans.items()],
        "subnets": [{"id": subnet_id, "cidr": cidr} for cidr, subnet_id in subnets.items()]},
      "graph": {"nodes": graph_nodes, "edges": graph_edges},
      "coverage": {"devices": len(devices), "parsed_devices": len(devices), "supported_devices": supported_count,
        "unsupported_devices": len(devices) - supported_count, "configs_available": sum(d["config_available"] for d in devices),
        "configs_complete": sum(d["config_complete"] for d in devices),
        "startup_configs_available": sum(d["startup_config_available"] for d in devices), "links": len(links),
        "resolved_links": len(links) - unresolved, "unresolved_links": unresolved,
        "command_families_supported": ["VTY transport", "username/enable credentials", "SNMP community"],
        "rules_evaluated": [{"rule_id": rule, "status": "evaluated", "evaluated_units": count, "scope": "devices with complete running config"}
          for rule, count in rules_evaluated.items()],
        "rules_skipped": [{"rule_id": rule, "status": "skipped", "reason": "running configuration unavailable", "units": count}
          for rule, count in rules_skipped.items() if count]},
      "findings": findings, "warnings": [], "summary": {"total": len(findings), **dict(Counter(f["severity"] for f in findings))},
      "algorithm": {"code_name": "INVARIANT Network Rules", "version": "1.0", "policy": "Explicit configuration observations only; no reachability inference."},
      "limitations": ["This report examines a saved Packet Tracer model, not live device state.",
        "Only the explicitly listed IOS command families were evaluated.",
        "Physical links do not prove forwarding or reachability.",
        "Unknown device semantics and missing configurations are shown as coverage gaps."],
    }


def verify_report(report, artifact_sha256):
    by_device = {device["id"]: device for device in report["network"]["devices"]}
    for finding in report["findings"]:
        if finding["rule_id"] not in {"NET001", "NET002", "NET003"} or not finding["evidence"]:
            return False
        for evidence in finding["evidence"]:
            device = by_device.get(evidence.get("device_id"))
            if not device or evidence.get("artifact_sha256") != artifact_sha256:
                return False
            lines = device["config"]
            if evidence["line"] < 1 or evidence["end_line"] > len(lines):
                return False
            expected = "\n".join(lines[evidence["line"] - 1:evidence["end_line"]])
            if expected != evidence["snippet"] or hashlib.sha256("\n".join(lines).encode()).hexdigest() != evidence.get("normalized_text_sha256"):
                return False
            if "[REDACTED]" not in evidence["snippet"] and re.search(r"(?i)(password|secret|community|key-string)\s+(?:\d+\s+)?[^\s]+", evidence["snippet"]):
                return False
    return True
