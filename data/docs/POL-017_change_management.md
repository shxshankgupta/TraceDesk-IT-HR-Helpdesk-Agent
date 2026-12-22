---
id: POL-017
title: Production Change Management and Release Policy
owner_team: Site Reliability Engineering
effective_date: 2026-03-05
version: "3.2"
---

# Production Change Management and Release Policy

## Objective

This policy minimizes customer-facing outages by defining testing, approval, rollout, and rollback standards for every production code, schema, and infrastructure change overseen by **Site Reliability Engineering (SRE)**.

## Change Risk Categories

1. **Standard (Pre-Approved)**: Low-risk, repeatable CI/CD deployments following automated unit, integration, and canary checks with a proven rollback path. No manual CAB meeting required.
2. **Normal (Peer + Owner Review)**: Significant schema migrations, authentication changes, API breaking versions, or multi-region network updates. Requires peer code review, staging verification, rollback plan, and Change Ticket approval at least 24 hours prior to execution.
3. **Emergency (Break-Glass)**: Urgent hotfixes addressing active P1/SEV-1 outages or critical zero-day vulnerabilities. Requires verbal or Slack approval from the on-call Incident Commander and Engineering Director, with retrospective documentation completed within 48 hours.

## Production Change Freeze Windows

No **Normal** changes may be deployed during scheduled freeze windows without VP of Engineering exception:
- Quarterly financial close: last 3 business days of each calendar quarter.
- Peak holiday retail window: November 24 through December 2 and December 23 through January 2.
- Major company customer summit weeks (announced 30 days in advance).

## Progressive Rollout and Rollback Standards

All customer-facing services must deploy progressively: 5% canary traffic for 15 minutes, 25% for 30 minutes, then 100%, monitoring error rate, p99 latency, and saturation SLOs. Any automated alert breaching error-budget thresholds triggers an immediate rollback within 5 minutes. Database migrations must follow the expand-and-contract pattern to stay backward-compatible across rollbacks.

## Audit Retention

Every production change links a Git pull request, CI build artifact SHA, approver identity, and deployment timestamp retained for 3 years in immutable audit logs for SOC 2 compliance. Requests for emergency freeze exceptions use `CHANGE_REQUEST` tickets routed to **SRE** (SLA: 1 hour for P1, 4 hours for P2).
