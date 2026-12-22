---
id: POL-018
title: Backup, Disaster Recovery, and Business Continuity Policy
owner_team: Site Reliability Engineering
effective_date: 2026-01-28
version: "2.3"
---

# Backup, Disaster Recovery, and Business Continuity Policy

## Purpose

NorthstarCorp maintains resilient backups and tested disaster recovery (DR) procedures to protect customer data and internal operations against hardware failure, cloud-region outages, accidental deletion, and ransomware attacks. This policy is owned by **Site Reliability Engineering (SRE)** with compliance oversight from **Information Security**.

## Recovery Objectives (RPO and RTO)

- **Tier-1 Critical Production Services** (Customer API, Billing, Identity SSO): Recovery Point Objective (**RPO**) <= 5 minutes; Recovery Time Objective (**RTO**) <= 1 hour.
- **Tier-2 Core Internal Services** (Helpdesk Ticketing, Data Warehouse, CI/CD): **RPO** <= 1 hour; **RTO** <= 4 hours.
- **Tier-3 Supporting Tools** (Internal Wikis, Sandbox Analytics): **RPO** <= 24 hours; **RTO** <= 24 hours.

## Backup Schedules and Immutability

Production relational databases take continuous write-ahead log (WAL) archives plus encrypted daily snapshots replicated cross-region at least 500 miles apart. All backup vaults enforce **immutable WORM (Write-Once-Read-Many) object lock** for a minimum of 35 calendar days so even compromised administrator credentials cannot purge recovery points. Monthly archival snapshots are retained for 12 months.

## Mandatory Restore Testing

Untested backups are not reliable backups. **SRE** runs automated sandbox restore verification checks every week for Tier-1 databases and executes a full regional failover DR drill **twice per year** (every 6 months). Restore drill results—including measured actual RTO/RPO versus targets—are documented and reviewed by **Information Security** within 10 business days.

## Crisis Communication

During a confirmed regional outage or P1 disaster, the Incident Commander posts status updates every 30 minutes to the public Status Page and internally in `#inc-bridge` until full recovery is declared. Data restoration requests for accidentally deleted user records must be filed as `BACKUP_RESTORE` tickets routed to **SRE** (P1 SLA: 1 hour; P2 SLA: 4 hours).
