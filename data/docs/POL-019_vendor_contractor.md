---
id: POL-019
title: Contractor and Third-Party Vendor Access Policy
owner_team: Legal & Compliance
effective_date: 2026-02-12
version: "2.0"
---

# Contractor and Third-Party Vendor Access Policy

## Governance and Ownership

Every external contractor, agency consultant, and third-party vendor interacting with NorthstarCorp staff or systems must have a named full-time employee **Sponsor** accountable for their onboarding, conduct, access scope, and timely offboarding. **Legal & Compliance**, **Information Security**, and **Identity & Access Management (IAM)** jointly administer this policy.

## Pre-Engagement Requirements

Before receiving a corporate email, Slack guest account, or VPN credential, a contractor or vendor must have:
1. An executed Master Services Agreement (MSA) or Independent Contractor Agreement plus a signed Confidentiality/NDA clause verified by **Legal & Compliance**.
2. A completed background check (where applicable for roles accessing Restricted data or production systems).
3. A Vendor Security Assessment approved by **Information Security** if the vendor hosts or processes Confidential/Restricted data.

## Scoped Access and Account Expiration

Contractor accounts receive segregated email identities (`contractor.name@ext.northstarcorp.com` or clearly labeled external badges) and never inherit full-time employee default groups such as `#all-company` or company-wide Google Drives. Maximum initial access grant duration is **90 calendar days** (matching `POL-001` VPN rules). Sponsors receive renewal prompts at Day 75 and Day 85; unrenewed contractor accounts are automatically suspended on Day 90.

## Hardware and Tooling Expectations

Contractors accessing source code or production systems must use a NorthstarCorp-managed laptop or approved Virtual Desktop Infrastructure (VDI) workspace—personal laptops are not permitted for source-code cloning. Exceptions require written CISO approval.

## Offboarding and Contract Termination

Sponsors must notify **Human Resources** and **IAM** at least 3 business days prior to planned contract completion, and immediately (within 15 minutes) for early termination for cause. All tokens, VPN certs, Slack guest links, and physical badges are revoked immediately on the end date. Onboarding requests use `VENDOR_ACCESS` tickets (SLA: 48 hours standard).
