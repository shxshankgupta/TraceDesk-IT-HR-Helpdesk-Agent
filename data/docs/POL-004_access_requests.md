---
id: POL-004
title: System Access Requests and Least-Privilege Policy
owner_team: Identity & Access Management
effective_date: 2026-03-01
version: "2.0"
---

# System Access Requests and Least-Privilege Policy

## Guiding Principle

NorthstarCorp enforces the principle of least privilege: every employee, contractor, and automated workload receives only the minimum permissions necessary to perform assigned duties for the shortest required duration. This policy is administered by **Identity & Access Management (IAM)** with oversight from **Information Security**.

## Standard Access Request Workflow

Employees requesting access to business applications, cloud accounts, Git repositories, or production databases must submit an `ACCESS_REQUEST` ticket specifying:
1. Target system name and environment (development, staging, or production).
2. Specific role or permission group requested.
3. Business justification and expected duration.

All standard non-production access requires manager approval within 5 business days. Production read-only access requires both manager approval and the system owner's approval. Production write or administrator access requires manager approval, system owner approval, and **Information Security** sign-off. Requests left unapproved for 14 calendar days are closed automatically.

## Just-In-Time (JIT) Privileged Access

Standing administrator privileges in AWS Production, GCP Production, and customer-facing Kubernetes clusters are prohibited. Engineers use the JIT elevation portal to request temporary elevated roles lasting a maximum of 4 hours per session. All JIT sessions are recorded and logged to the central SIEM for 365 calendar days.

## Quarterly Access Reviews

Every quarter (Q1–Q4), system owners and people managers must complete an access recertification campaign within 10 business days of notification. Accounts not explicitly re-approved by day 12 are automatically suspended by **IAM** pending review. Dormant accounts showing no SSO login activity for 45 consecutive calendar days are suspended automatically; accounts inactive for 90 days are deprovisioned.

## Transfer and Offboarding

When an employee transfers internally between departments, their previous department's access groups must be revoked within 5 business days of the transfer effective date. Voluntary offboarding triggers access revocation at 5:00 PM local time on the employee's final working day. Involuntary terminations trigger immediate revocation within 15 minutes of notification from **Human Resources**.

## SLA Targets

Standard application access requests carry a 24-hour SLA after all required approvals are recorded. Urgent production incident break-glass access is handled by the on-call **Site Reliability Engineering** lead with a 1-hour SLA and mandatory post-incident audit within 48 hours.
