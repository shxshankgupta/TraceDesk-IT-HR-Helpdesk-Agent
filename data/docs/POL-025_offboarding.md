---
id: POL-025
title: Employee Offboarding and Separation Policy
owner_team: Human Resources
effective_date: 2026-01-22
version: "2.7"
---

# Employee Offboarding and Separation Policy

## Purpose and Coordination

This policy ensures dignified, compliant, and secure offboarding when an employee resigns, retires, completes a contract, or is separated. Offboarding spans **Human Resources**, **Identity & Access Management (IAM)**, **Workplace IT**, **Finance Operations**, and **Workplace Facilities**.

## Notice Periods and Final Documentation

Voluntary resignations require standard written notice to the employee's manager and **Human Resources** (at least 10 business days / 2 weeks recommended in the US, or per local employment contract/statutory notice period in EMEA and APAC). Upon receiving notice, **Human Resources** initiates the Offboarding Checklist ticket (`OFFBOARDING`) and schedules a confidential 30-minute exit interview prior to the final working day.

## Access Revocation Timelines

- **Voluntary Departure**: Okta SSO, VPN, Slack, GitLab, Google Workspace, and cloud credentials are revoked at **5:00 PM local time** on the employee's final working day.
- **Involuntary Termination**: All digital and physical badge access is revoked **immediately (within 15 minutes)** of HR authorization, while an active security session-termination script flushes open OAuth tokens and mobile work profiles.

Managers must transfer ownership of critical Google Drive folders, Notion pages, Git repositories, and scheduled Cron/CI secrets before the final working day.

## Hardware Return and Final Pay

Company laptops, monitors, YubiKeys, and office badges must be returned on the final day (or shipped via prepaid courier within **5 business days** for remote employees, per `POL-002`). Final paycheck, accrued eligible vacation payout (`POL-005`), and approved pending expense reimbursements (`POL-006`) are issued according to statutory state/national deadlines—on the final working day where mandated (e.g., California), or otherwise within the next payroll cycle.

## Email Forwarding and Archiving

Departing employees' corporate email accounts are placed in a **90-day archived vault** with an automatic out-of-office reply pointing external contacts to the designated manager or team alias. Permanent archival retention follows `POL-011`. Support SLA for urgent involuntary revocations is **15 minutes** (P1); voluntary offboarding tickets carry a 24-hour SLA.
