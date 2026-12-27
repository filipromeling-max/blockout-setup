---
id: card-payments
title: Pay by card
status: idea
target: docs/architecture/target.blockout.json
adds: [payments]
changes: [orders]
depends: []
---

## Goal
A customer pays while placing the order.

## Context
Orders are paid by invoice today. The Orders API charges the card before it publishes the order.

## Acceptance checks
- [ ] A paid order reaches the worker
- [ ] A declined card gives a clear message and no order
