# Demo company network requirements

## Business context

Northstar Services operates a public guest portal, a finance ledger database, and a payroll/ERP server. Guests use a separate VLAN and must not access Finance, Payroll/ERP, or the IT management network. Guest traffic may use DNS and HTTPS; IT administration is restricted to the management VLAN.

## Expected configuration evidence

- VLAN 30 is the guest network (`10.30.0.0/24`).
- VLAN 20 contains Finance (`10.20.0.0/24`).
- VLAN 10 contains Payroll/ERP (`10.10.0.0/24`).
- VLAN 99 is reserved for IT management (`10.99.0.0/24`).
- `GUEST-ISOLATION` is attached inbound to the guest router subinterface and denies guest traffic to Finance, Payroll/ERP, and IT management before allowing the stated DNS/HTTPS services.
- Router management settings also need review. Any credential/community strings in the topology are fake demo canaries, not live secrets.

This document is business context only. Verify each conclusion against the saved configuration evidence. The current network analyzer reports explicit Telnet, cleartext credential, and SNMP write-community observations; it does not yet evaluate ACL reachability or prove the guest-isolation policy.

The paired `.pkt` is generated as an Invaria decoder/upload demo and embeds the label `8.2.2-demo`. It is not represented as a file saved by Cisco Packet Tracer. The credential and community values are deliberately fake canaries so redaction can be demonstrated safely.
