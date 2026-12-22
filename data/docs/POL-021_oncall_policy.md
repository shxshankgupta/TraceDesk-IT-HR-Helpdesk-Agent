---
id: POL-021
title: On-Call Rotation, Incident Paging, and Compensation Policy
owner_team: Site Reliability Engineering
effective_date: 2026-02-01
version: "2.4"
---

# On-Call Rotation, Incident Paging, and Compensation Policy

## Rotation Structure

Engineering, **Site Reliability Engineering (SRE)**, **Network Engineering**, and **Information Security** maintain 24/7 PagerDuty on-call rotations to respond to critical production and corporate-infrastructure outages. Each rotation requires at least 4 eligible engineers so no individual serves more than one 7-day shift per 4 weeks. Primary and secondary responders swap shifts every Monday at 9:00 AM Pacific Time.

## Acknowledgment and Escalation SLAs

- **P1 / SEV-1 Pages**: Primary responder must acknowledge within **15 minutes** (24/7). Unacknowledged pages escalate automatically to the secondary responder after 15 minutes and to the Engineering Manager after 30 minutes.
- **P2 / SEV-2 Pages**: Primary responder must acknowledge within **30 minutes** during business hours and **60 minutes** after hours.
- **P3 / Non-Urgent Alerts**: Routed to ticket queues only; must NOT page engineers between 10:00 PM and 7:00 AM local time.

## Standby Stipend and Comp Time

Full-time salaried engineers scheduled on a 7-day primary on-call rotation receive a **USD 400 weekly standby stipend** (USD 550 during major company holiday weeks) paid automatically via bi-weekly payroll. Additionally, if an engineer handles active incident response totaling more than 2 hours overnight (10:00 PM–7:00 AM local time), they are entitled to **half a day of flexible recovery rest** the following workday without deducting from vacation leave.

## Alert Hygiene and Burnout Prevention

Teams must review noisy paging alerts during weekly operational meetings. Any rotation triggering more than 10 after-hours pages per week for two consecutive weeks triggers a mandatory reliability sprint to fix root causes, tune thresholds, or retire redundant monitors. Runbooks linked from PagerDuty alerts must be verified quarterly so responders have accurate diagnostic steps at 3:00 AM.

## Handover and Swap Etiquette

Outgoing primary responders must share a brief written handover note in the team Slack channel each Monday before 9:00 AM Pacific Time summarizing open incidents, silenced alerts, and upcoming maintenance windows. Engineers who need to swap a shift due to illness or planned leave must secure a confirmed peer volunteer in PagerDuty at least 48 hours beforehand whenever possible. Swap requests and PagerDuty onboarding changes use `ONCALL_SUPPORT` tickets routed to **SRE** (SLA: 24 hours).
