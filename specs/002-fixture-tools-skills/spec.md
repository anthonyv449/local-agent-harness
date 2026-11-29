# Feature Specification — Fixture discovery and trusted skills

**Feature Branch** `002-fixture-tools-skills`  
**Status** Implemented and verified. See the [discovery benchmark](../../docs/experiments/fixture-discovery-v1.md).

## User Scenarios & Testing

### User Story 1 — Discover available fixtures

An operator can enable discovery so the model can obtain approved fixture IDs without receiving them in the task. Listing returns only the configured IDs. Existing read permission checks apply to every subsequent call.

### User Story 2 — Select a trusted skill

An operator can explicitly select a bundled instruction-only skill. Only that skill's instructions are loaded into model context. Skill text cannot change the tools or permissions available to the run.

## Requirements

- **FR-001** Offer list_fixtures with an empty argument object through the native tool dispatcher when discovery is enabled.
- **FR-002** Resolve reads through the existing fixture catalog. Reject invalid discovery calls and unregistered skills.
- **FR-003** Record selected skill and tool outcomes without logging fixture contents.
- **FR-004** Compare read-only, discovery, and discovery plus skill on the same hidden-ID tasks.

## Success Criteria

Offline tests verify list dispatch and boundaries. The live benchmark records successful discovery, required reads, exact answers, and latency for every condition.

## Scope

Use synthetic fixtures. Evaluate the official MCP SDK as an integration candidate. Website repository tools and third-party code execution require their own scoped feature.
