# Invaria investigation

1 relevant static candidate(s) require review; the question is not proven true at runtime.

Static evidence does not establish runtime execution or exploitability.

````json
{
  "id": "c76fd6f7-f736-4ec7-b8d7-5a5bb7019a70",
  "kind": "investigation",
  "status": "completed",
  "scan_id": "2b422e7f-43fb-411f-b397-c4431edd2d5c",
  "baseline_scan_id": null,
  "created_at": "2026-12-06T14:50:53.184393+00:00",
  "updated_at": "2026-12-06T14:50:53.192018+00:00",
  "request": {
    "scan_id": "2b422e7f-43fb-411f-b397-c4431edd2d5c",
    "question": "Can another user or tenant access these records?",
    "baseline_scan_id": null,
    "intent": "authorization",
    "entity_id": null,
    "use_model": false
  },
  "result": {
    "schema_version": 1,
    "kind": "investigation",
    "scan_id": "2b422e7f-43fb-411f-b397-c4431edd2d5c",
    "commit": "fixture-v1",
    "question": "Can another user or tenant access these records?",
    "intent": "authorization",
    "conclusion": "candidate_requires_review",
    "observations": [
      {
        "classification": "candidate_requires_review",
        "finding_id": "9a14a1dfdcf03f74d897",
        "text": "Request-controlled input reaches Order.findByPk without a recognized owner or tenant constraint in that lookup.",
        "evidence_ids": [
          "733e7df537f446e5f56f",
          "517e3b53936dd6f85aef"
        ]
      },
      {
        "classification": "observed_fact",
        "text": "The saved graph contains these bounded structural paths; edges do not prove runtime execution.",
        "evidence_ids": []
      }
    ],
    "evidence": [
      {
        "id": "733e7df537f446e5f56f",
        "file": "routes.ts",
        "line": 4,
        "end_line": 4,
        "snippet": "app.get('/api/orders/:id', authenticate, getOrder);",
        "kind": "route"
      },
      {
        "id": "517e3b53936dd6f85aef",
        "file": "controller.ts",
        "line": 3,
        "end_line": 3,
        "snippet": "  const order = await Order.findByPk(id);",
        "kind": "lookup"
      }
    ],
    "paths": [
      {
        "node_ids": [
          "d03b17a6fc787f7ad8b0",
          "76385eb3e12e36c12cda",
          "620af8c3bc2c514545c2",
          "b0426c8bccbb60dc9429"
        ],
        "edges": [
          {
            "source": "d03b17a6fc787f7ad8b0",
            "target": "76385eb3e12e36c12cda",
            "kind": "CALLS"
          },
          {
            "source": "76385eb3e12e36c12cda",
            "target": "620af8c3bc2c514545c2",
            "kind": "QUERIES"
          },
          {
            "source": "620af8c3bc2c514545c2",
            "target": "b0426c8bccbb60dc9429",
            "kind": "READS"
          }
        ],
        "classification": "extracted-structure"
      }
    ],
    "unresolved_conditions": [
      "Static observations and candidates only. Runtime execution, business enforcement and exploitability remain unproven.",
      "The resource is user- or tenant-scoped; confirm its intended access policy.",
      "External middleware, database row policies, and post-query checks require manual review.",
      "Authentication-like middleware is present; its implementation is not proven."
    ],
    "steps": [
      "Resolved the selected entity against this saved scan's graph.",
      "Traversed extracted relationships with hop and visit limits.",
      "Retrieved only saved candidates and their existing source evidence.",
      "Separated observations, review candidates and unknowns without changing findings or reviewer decisions."
    ],
    "entity_choices": [],
    "supported_questions": {
      "authorization": "Can another user or tenant access these records?",
      "sensitive_writes": "Which endpoints can change sensitive business values?",
      "path": "How does this request reach the database?",
      "changes": "What changed after the fix?"
    },
    "model_explanation": {
      "status": "not-requested"
    },
    "entity": {
      "id": "d03b17a6fc787f7ad8b0",
      "kind": "Route",
      "label": "GET /api/orders/:id",
      "file": "routes.ts",
      "line": 4
    },
    "findings": [
      {
        "id": "9a14a1dfdcf03f74d897",
        "rule_id": "BOLA001",
        "title": "Potential broken object-level authorization",
        "route": "GET /api/orders/:id",
        "severity": "high",
        "evidence": [
          {
            "id": "733e7df537f446e5f56f",
            "file": "routes.ts",
            "line": 4,
            "end_line": 4,
            "snippet": "app.get('/api/orders/:id', authenticate, getOrder);",
            "kind": "route"
          },
          {
            "id": "517e3b53936dd6f85aef",
            "file": "controller.ts",
            "line": 3,
            "end_line": 3,
            "snippet": "  const order = await Order.findByPk(id);",
            "kind": "lookup"
          }
        ],
        "trace": {
          "schema_version": 1,
          "paths": [
            {
              "steps": [
                {
                  "node_id": "d03b17a6fc787f7ad8b0",
                  "label": "GET /api/orders/:id",
                  "kind": "Route",
                  "file": "routes.ts",
                  "line": 4,
                  "evidence_ids": [
                    "733e7df537f446e5f56f"
                  ],
                  "relationship": "ENTRY",
                  "classification": "extracted-structure"
                },
                {
                  "node_id": "76385eb3e12e36c12cda",
                  "label": "getOrder",
                  "kind": "Function",
                  "file": "controller.ts",
                  "line": 1,
                  "evidence_ids": [],
                  "relationship": "CALLS",
                  "classification": "extracted-structure"
                },
                {
                  "node_id": "620af8c3bc2c514545c2",
                  "label": "Order.findByPk",
                  "kind": "Query",
                  "file": "controller.ts",
                  "line": 3,
                  "evidence_ids": [
                    "517e3b53936dd6f85aef"
                  ],
                  "relationship": "QUERIES",
                  "classification": "extracted-structure"
                },
                {
                  "node_id": "b0426c8bccbb60dc9429",
                  "label": "Order",
                  "kind": "Model",
                  "file": null,
                  "line": null,
                  "evidence_ids": [],
                  "relationship": "READS",
                  "classification": "extracted-structure"
                }
              ],
              "edges": [
                {
                  "source": "d03b17a6fc787f7ad8b0",
                  "target": "76385eb3e12e36c12cda",
                  "kind": "CALLS"
                },
                {
                  "source": "76385eb3e12e36c12cda",
                  "target": "620af8c3bc2c514545c2",
                  "kind": "QUERIES"
                },
                {
                  "source": "620af8c3bc2c514545c2",
                  "target": "b0426c8bccbb60dc9429",
                  "kind": "READS"
                }
              ]
            }
          ],
          "incomplete": false,
          "interpretation": "Static extracted structure; branches, runtime execution and exploitability are unproven.",
          "observed_controls": []
        },
        "algorithm": {
          "code_name": "INVARIANT",
          "version": "1.1",
          "hypothesis": "A request-controlled object reference reaches a private data operation without a proven server-side scope predicate.",
          "decision": "reported",
          "evidence_gate": {
            "required_kinds": [
              "lookup",
              "route"
            ],
            "observed_kinds": [
              "lookup",
              "route"
            ],
            "missing_kinds": [],
            "passed": true,
            "interprocedural_trace": false
          },
          "proven_controls": [],
          "policy": {
            "matched_invariants": [],
            "coverage": "no repository policy matched"
          },
          "risk_signals": [
            "private-data operation"
          ],
          "unresolved_conditions": [
            "The resource is user- or tenant-scoped; confirm its intended access policy.",
            "External middleware, database row policies, and post-query checks require manual review.",
            "Authentication-like middleware is present; its implementation is not proven."
          ],
          "confidence_basis": "static evidence, not a calibrated probability",
          "confidence": 0.84
        }
      }
    ],
    "incomplete": false,
    "graph": {
      "nodes": [
        {
          "id": "b0426c8bccbb60dc9429",
          "kind": "Model",
          "label": "Order"
        },
        {
          "id": "d03b17a6fc787f7ad8b0",
          "kind": "Route",
          "label": "GET /api/orders/:id",
          "file": "routes.ts",
          "line": 4
        },
        {
          "id": "76385eb3e12e36c12cda",
          "kind": "Function",
          "label": "getOrder",
          "file": "controller.ts",
          "line": 1
        },
        {
          "id": "620af8c3bc2c514545c2",
          "kind": "Query",
          "label": "Order.findByPk",
          "file": "controller.ts",
          "line": 3
        }
      ],
      "edges": [
        {
          "source": "d03b17a6fc787f7ad8b0",
          "target": "76385eb3e12e36c12cda",
          "kind": "CALLS"
        },
        {
          "source": "76385eb3e12e36c12cda",
          "target": "620af8c3bc2c514545c2",
          "kind": "QUERIES"
        },
        {
          "source": "620af8c3bc2c514545c2",
          "target": "b0426c8bccbb60dc9429",
          "kind": "READS"
        }
      ]
    },
    "summary": "1 relevant static candidate(s) require review; the question is not proven true at runtime."
  }
}
````
