---
id: POL-016
title: Cloud Resource Usage, Tagging, and Cost Control Policy
owner_team: Site Reliability Engineering
effective_date: 2026-02-28
version: "2.2"
---

# Cloud Resource Usage, Tagging, and Cost Control Policy

## Scope

This policy establishes governance, mandatory tagging, budget alerts, and decommissioning standards across NorthstarCorp's AWS, GCP, and Azure cloud accounts managed jointly by **Site Reliability Engineering (SRE)** and **Finance Operations**.

## Mandatory Resource Tagging

Every cloud instance, database, storage bucket, Kubernetes namespace, and serverless function created via Terraform or console must carry five required tags:
- `owner_team` (e.g., `payments`, `data-platform`, `sre`)
- `environment` (`dev`, `staging`, `prod`)
- `cost_center` (valid 4-digit Finance code)
- `data_classification` (`public`, `internal`, `confidential`, `restricted`)
- `expiry_date` (mandatory for `dev` and sandbox resources; max 90 days)

Untagged non-production resources are automatically quarantined by cloud custodian bots after 7 calendar days and terminated after 14 calendar days if unclaimed.

## Budget Guardrails and Approval Thresholds

Sandbox and engineering teams operate with a default monthly cloud budget of USD 2,500 per team. Requests increasing monthly recurring cloud spend by more than USD 1,000 require **SRE** architecture review; increases above USD 5,000 per month require VP of Engineering and **Finance Operations** sign-off. Automated FinOps anomaly alerts fire when daily spend exceeds 125% of the trailing 14-day average.

## Non-Production Scheduling and Right-Sizing

Development and QA compute clusters without active automated tests must shut down automatically on weekdays between 8:00 PM and 7:00 AM local hub time and throughout weekends, saving an estimated 60% on idle compute. GPU instances (`p4d`, `g5`, `A100`) require a Jira justification and auto-expire after 14 days unless explicitly renewed.

## Security Defaults

Public S3/GCS buckets, `0.0.0.0/0` SSH/RDP ingress rules, and static long-lived IAM user access keys are blocked by Organization Service Control Policies (SCPs). Exceptions require time-bound approval from **Information Security** and **SRE** (maximum 30 days). Requests are tracked via `CLOUD_RESOURCE` tickets with a 24-hour standard SLA (4-hour SLA for P2 quota blocks).
