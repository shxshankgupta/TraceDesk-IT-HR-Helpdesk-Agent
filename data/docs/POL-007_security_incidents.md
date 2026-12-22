---
id: POL-007
title: Security Incident Response Policy
owner_team: Information Security
effective_date: 2026-01-20
version: "2.8"
---

# Security Incident Response Policy

## Mandate and Severity Classification

This policy defines how NorthstarCorp detects, reports, contains, and recovers from cybersecurity incidents. All employees, contractors, and vendors must report suspected security events immediately to **Information Security** via a `SECURITY_INCIDENT` ticket, the `#sec-report` Slack channel, or the 24/7 hotline.

Severity levels are defined as follows:
- **SEV-1 / P1 (Critical)**: Confirmed ransomware, active unauthorized access to production customer data, exposed root cloud credentials, or loss of regulated PII/PHI. Target acknowledgment SLA: 15 minutes; initial containment target: 1 hour.
- **SEV-2 / P2 (High)**: Suspected phishing compromise with credentials entered, malware alert on a corporate laptop, or leaked non-production API token in a public repository. Target acknowledgment SLA: 1 hour; containment target: 4 hours.
- **SEV-3 / P3 (Medium)**: Suspicious phishing email reported without click, minor policy misconfiguration, or lost locked mobile device with remote wipe pending. Target SLA: 8 hours.

## Mandatory Reporting Window

Any employee who clicks a suspicious link, loses a corporate device, accidentally emails sensitive customer data to the wrong recipient, or commits secrets to Git must notify **Information Security** within 1 hour of discovery (and within 2 hours for lost/stolen laptops). Honest, timely reporting is strictly protected under our blameless security culture; concealing a suspected incident is a disciplinary offense.

## Containment and Evidence Preservation

Employees must NOT attempt to investigate malware, delete suspicious logs, wipe infected machines, or negotiate with threat actors independently. If ransomware or unusual encryption activity appears, disconnect the workstation from Wi-Fi and Ethernet immediately without powering it off, then wait for **Information Security** forensic instructions.

## Regulatory Notification and Post-Mortem

Under GDPR and applicable breach-notification statutes, **Legal & Compliance** determines whether external regulatory notification is required within 72 hours of confirming a personal-data breach. Within 5 business days of closing any SEV-1 or SEV-2 incident, the Incident Commander publishes a blameless Post-Incident Review (PIR) documenting root cause, detection gap, timeline, and tracked remediation tickets with due dates.

## Annual Tabletop Exercises

**Information Security** and **Site Reliability Engineering** run at least 2 live tabletop simulation exercises per year covering cloud credential compromise and supply-chain attacks.
