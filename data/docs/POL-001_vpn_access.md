---
id: POL-001
title: Corporate VPN Access Policy
owner_team: Network Engineering
effective_date: 2026-01-15
version: "2.3"
---

# Corporate VPN Access Policy

## Purpose and Scope

This policy governs remote access to internal corporate networks, cloud staging environments, and private source-code repositories via the NorthstarCorp GlobalProtect VPN service. It applies to all full-time employees, part-time staff, contractors, and authorized third-party vendors working outside corporate office Wi-Fi networks.

## Standard Connection Rules

All off-site access to internal resources—including Jira, GitLab, internal databases, and the ERP finance portal—must pass through the encrypted GlobalProtect VPN tunnel using WireGuard or IPSec AES-256 encryption. Split tunneling is disabled for production subnets and permitted only for general public internet traffic when using a corporate-managed laptop. Employees may not disable the VPN client while connected to public Wi-Fi networks at airports, cafes, or hotels.

## Requesting VPN Access

Full-time employees receive standard VPN access automatically on their start date through the Identity & Access Management (IAM) onboarding workflow. Contractors and interns require a `ticket_create` request routed to **Network Engineering** with written approval from their sponsoring Director. Temporary contractor VPN access expires automatically after 90 calendar days and must be renewed at least 5 business days before expiration.

## Multi-Factor Authentication and Session Limits

Every VPN session requires Okta Verify push notification or a FIDO2 hardware security key (YubiKey). SMS one-time passcodes are strictly prohibited for VPN authentication. Idle VPN sessions disconnect automatically after 4 hours, and all active sessions require re-authentication every 12 hours. Devices that have not checked in with Jamf or Intune endpoint compliance within the past 72 hours are automatically blocked from establishing a VPN tunnel.

## Troubleshooting and Support SLAs

Users experiencing connection drops or certificate errors should first clear cached credentials in the GlobalProtect client and verify their device clock is synchronized within 60 seconds of NTP time. If the problem persists, submit an IT ticket categorized as `VPN_ISSUE`. P1 enterprise-wide VPN outages carry a 1-hour SLA response target handled jointly by **Network Engineering** and **IT Operations**; individual P2 lockouts carry a 4-hour SLA; standard P3 configuration requests carry a 24-hour SLA.

## Prohibited Activities and Exceptions

Peer-to-peer file sharing, cryptocurrency mining, and routing personal streaming services through the corporate VPN gateway are strictly forbidden. Travel to restricted jurisdictions requires a dedicated loaner laptop and pre-approval from **Information Security** at least 10 business days prior to departure. Violations of this policy may result in immediate revocation of VPN credentials and referral to **Human Resources**.
