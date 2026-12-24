# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](http://keepachangelog.com/en/1.0.0/)
and this project adheres to [Semantic Versioning](http://semver.org/spec/v2.0.0.html).

<!-- insertion marker -->
## [v2.3.0](https://github.com/raykipkorir/pydaraja/releases/tag/v2.3.0) - 2026-12-24

<small>[Compare with v2.2.1](https://github.com/raykipkorir/pydaraja/compare/v2.2.1...v2.3.0)</small>

### Features

- add STK push callback parsing ([df6d2a5](https://github.com/raykipkorir/pydaraja/commit/df6d2a52b43dbb7150b77fb0155cdeb20c267e4c))

## [v2.2.1](https://github.com/raykipkorir/pydaraja/releases/tag/v2.2.1) - 2026-12-23

<small>[Compare with v2.2.0](https://github.com/raykipkorir/pydaraja/compare/v2.2.0...v2.2.1)</small>

### Build and Chores

- set ruff's rules explicitly and match pre-commit ([80d9142](https://github.com/raykipkorir/pydaraja/commit/80d9142780a492967bfc56f7c5b88fd950e01a2d))
- bump ruff ([c6687b7](https://github.com/raykipkorir/pydaraja/commit/c6687b7155d4fb12f2363efd4df834a8f2a8957b))
- switch from pip and tox to uv ([a041310](https://github.com/raykipkorir/pydaraja/commit/a0413101c01342cddcdec10741e9e472a5e17398))
- use the new name of the publish action's skip-existing input ([79adc34](https://github.com/raykipkorir/pydaraja/commit/79adc34ef424332c4e73648063e4e9bb4635fc27))

## [v2.2.0](https://github.com/raykipkorir/pydaraja/releases/tag/v2.2.0) - 2026-12-23

<small>[Compare with v2.1.1](https://github.com/raykipkorir/pydaraja/compare/v2.1.1...v2.2.0)</small>

### Features

- add B2C payments ([6228833](https://github.com/raykipkorir/pydaraja/commit/62288333a60bacec2e74b4b554bcf02ccb9b22c6))
- add C2B payments ([2860dea](https://github.com/raykipkorir/pydaraja/commit/2860dea6191876872e6f5054d431932f9e36581a))
- add account balance ([2b7843f](https://github.com/raykipkorir/pydaraja/commit/2b7843ffe63ed47cc2a3ab2b146c4791e0fa5011))
- add transaction status ([7c09c87](https://github.com/raykipkorir/pydaraja/commit/7c09c87feb31b72d94909a6ad97e07a5bcf2d192))
- return typed results from STK push and its status query ([f9c94c6](https://github.com/raykipkorir/pydaraja/commit/f9c94c64f9167c8ada62b77e8e686031ce86aa69))
- add the groundwork for initiator services and recover rejected tokens ([b29ca13](https://github.com/raykipkorir/pydaraja/commit/b29ca13d37ba8de5e847fc84591371aad4787408))

### Build and Chores

- bump setuptools-scm from 8.3.1 to 10.3.4 ([34707a0](https://github.com/raykipkorir/pydaraja/commit/34707a044b7722c4e2c6d25bccb312a88c898c2b))
- bump pypa/gh-action-pypi-publish ([18bd235](https://github.com/raykipkorir/pydaraja/commit/18bd23546edfc7e6337394e68c1d51626c19b09f))
- let each Python version install the dev tools it supports ([980b40c](https://github.com/raykipkorir/pydaraja/commit/980b40cd84a263774e44ff64c25bc46ddc7406d3))
- match the pre-commit ruff version to CI (#42) ([9b333f3](https://github.com/raykipkorir/pydaraja/commit/9b333f3be9598b0c5813dd7e3ea119e895a967ff))
- update pytest requirement from ~=8.3.1 to ~=9.2.0 ([fc0a98d](https://github.com/raykipkorir/pydaraja/commit/fc0a98dc96c10602bb99fde2fb6b6571fba6def6))
- update checkout and setup-python to v7 and check for updates monthly (#35) ([618106d](https://github.com/raykipkorir/pydaraja/commit/618106d420860ed37cdcf292db179e4a31535bcb))

## [v2.1.1](https://github.com/raykipkorir/pydaraja/releases/tag/v2.1.1) - 2026-12-22

<small>[Compare with v2.1.0](https://github.com/raykipkorir/pydaraja/compare/v2.1.0...v2.1.1)</small>

### Bug Fixes

- add the country code to phone numbers without a prefix ([28139c4](https://github.com/raykipkorir/pydaraja/commit/28139c4d14bfe35701b64a2ad8b83f7fcdea75d5))

### Docs

- use shields.io for the PyPI version badge ([f5c6f03](https://github.com/raykipkorir/pydaraja/commit/f5c6f03e7fa76684a834fc9ab1c5f2ad6ac05f9b))
- tighten the README intro ([67aa2aa](https://github.com/raykipkorir/pydaraja/commit/67aa2aaf54cd6554077e253e0d3c90fff2040d3e))

### Tests

- require 100% coverage and add README badges ([847cad1](https://github.com/raykipkorir/pydaraja/commit/847cad10f529456f8a51123e1e72bdde5c3fc18e))

## [v2.1.0](https://github.com/raykipkorir/pydaraja/releases/tag/v2.1.0) - 2026-12-22

<small>[Compare with v2.0.0](https://github.com/raykipkorir/pydaraja/compare/v2.0.0...v2.1.0)</small>

### Features

- add a DarajaError base class and support Python 3.10 and 3.11 ([53a316c](https://github.com/raykipkorir/pydaraja/commit/53a316c2fe7553d7fb6837fb66dec91a2fa3b3f3))

## [v2.0.0](https://github.com/raykipkorir/pydaraja/releases/tag/v2.0.0) - 2026-12-22

<small>[Compare with v1.0.0](https://github.com/raykipkorir/pydaraja/compare/v1.0.0...v2.0.0)</small>

### Breaking changes

- Unrecognised 400 responses raise an exception instead of being returned.
- Server errors (502, 503 and 504) that persist raise an exception instead of returning `None`.
- `trigger_stk_push` raises `InvalidAccountReferenceError` if the account reference is empty or longer than 12 characters. This includes the default set on the gateway.
- `trigger_stk_push` is never resent automatically, because a resend could prompt the customer twice.

### Features

- enforce Daraja's 12-character account reference limit ([dfd5306](https://github.com/raykipkorir/pydaraja/commit/dfd5306bfeb228fb631d282dd0d369285975e965))
- allow an account reference per STK push ([0a999c2](https://github.com/raykipkorir/pydaraja/commit/0a999c215f188172b77bbb0cd5353a69ba58c8c7))

### Bug Fixes

- never resend an STK push automatically ([041ef58](https://github.com/raykipkorir/pydaraja/commit/041ef585d0d41ba4210ff46ec319bca8a520606e))
- raise on unrecognised 400 responses ([2c56a33](https://github.com/raykipkorir/pydaraja/commit/2c56a33f6c88bad293e8f42280193cf4268401f5))
- refresh expired tokens, repair retries and support till numbers ([412c039](https://github.com/raykipkorir/pydaraja/commit/412c039f273918dc1629d7a88c2cc1e9dc419257))

### Docs

- explain multi-tenant setup in the README ([842f35f](https://github.com/raykipkorir/pydaraja/commit/842f35fd9404cb7d349b2c7f7fe9eee506ca4952))
- describe token renewal, retries and exceptions in the README ([346023a](https://github.com/raykipkorir/pydaraja/commit/346023a36b29109f5c4dc1c48093be9fb14c9cdd))

### Build and Chores

- publish to PyPI when a release PR is merged ([711722f](https://github.com/raykipkorir/pydaraja/commit/711722f450fb040002cd0efa1fe090bf7e1a523a))

### Other Changes

- Add license type to metadata ([bc858ee](https://github.com/raykipkorir/pydaraja/commit/bc858ee55cbc92e5c66fe17156e6a20f575bb7c3))

## [v1.0.0](https://github.com/raykipkorir/pydaraja/releases/tag/v1.0.0) - 2026-01-25

<small>[Compare with v0.3.7](https://github.com/raykipkorir/pydaraja/compare/v0.3.7...v1.0.0)</small>

### Breaking changes

- Require Python 3.12 or later.
- Rename the gateway's `endpoint` argument to `api_host`.
- Set `callback_url` and `account_reference` on the gateway instead of in `trigger_stk_push`.
- Rename `transaction_desc` to `transaction_description` in `trigger_stk_push`.

## [v0.3.7](https://github.com/raykipkorir/pydaraja/releases/tag/v0.3.7) - 2025-06-08

<small>[Compare with v0.3.6](https://github.com/raykipkorir/pydaraja/compare/v0.3.6...v0.3.7)</small>

### Chore

- changes made after formating and linting with ruff ([ddc39ae](https://github.com/raykipkorir/pydaraja/commit/ddc39aeda3798dbb0e253ac4ab9da5afdeecf01d) by Raymond Kipkorir).
- update linting and ci/cd pipeline ([32ce726](https://github.com/raykipkorir/pydaraja/commit/32ce72642f325511402af76657449673470323f5) by Raymond Kipkorir).

## [v0.3.6](https://github.com/raykipkorir/pydaraja/releases/tag/v0.3.6) - 2024-07-25

<small>[Compare with v0.3.5](https://github.com/raykipkorir/pydaraja/compare/v0.3.5...v0.3.6)</small>

### Tests

- add tests ([16791c1](https://github.com/raykipkorir/pydaraja/commit/16791c1e32ae2f922d0b2582d698a395e7ff5286) by Raymond Kipkorir).

## [v0.3.5](https://github.com/raykipkorir/pydaraja/releases/tag/v0.3.5) - 2024-07-21

<small>[Compare with v0.3.4](https://github.com/raykipkorir/pydaraja/compare/v0.3.4...v0.3.5)</small>

### Features

- add retry policy and handle common response errors ([dd9ed6c](https://github.com/raykipkorir/pydaraja/commit/dd9ed6c839533e89cd82fbd47a7e1cd94d34030e) by Raymond Kipkorir).

### Code Refactoring

- code refactor ([e89e292](https://github.com/raykipkorir/pydaraja/commit/e89e292cc463c9cb5097fb643ed8100c06b868e3) by Raymond Kipkorir).

## [v0.3.4](https://github.com/raykipkorir/pydaraja/releases/tag/v0.3.4) - 2024-07-19

<small>[Compare with v0.3.2](https://github.com/raykipkorir/pydaraja/compare/v0.3.2...v0.3.4)</small>

## [v0.3.2](https://github.com/raykipkorir/pydaraja/releases/tag/v0.3.2) - 2024-07-19

<small>[Compare with v0.3.1](https://github.com/raykipkorir/pydaraja/compare/v0.3.1...v0.3.2)</small>

## [v0.3.1](https://github.com/raykipkorir/pydaraja/releases/tag/v0.3.1) - 2024-07-19

<small>[Compare with v0.3.0](https://github.com/raykipkorir/pydaraja/compare/v0.3.0...v0.3.1)</small>

### Bug Fixes

- return response obj rather than response data after a request ([5f30c15](https://github.com/raykipkorir/pydaraja/commit/5f30c15caca8dfc3a9f05a0741ba6dfe2aabe286) by Raymond Kipkorir).

## [v0.3.0](https://github.com/raykipkorir/pydaraja/releases/tag/v0.3.0) - 2024-07-18

<small>[Compare with v0.2.1](https://github.com/raykipkorir/pydaraja/compare/v0.2.1...v0.3.0)</small>

### Code Refactoring

- change implementation from functions to classes ([4c51acc](https://github.com/raykipkorir/pydaraja/commit/4c51acca302681564c42fb65eac83912102afe1f) by Raymond Kipkorir).

## [v0.2.1](https://github.com/raykipkorir/pydaraja/releases/tag/v0.2.1) - 2023-07-15

<small>[Compare with v0.2.0](https://github.com/raykipkorir/pydaraja/compare/v0.2.0...v0.2.1)</small>

## [v0.2.0](https://github.com/raykipkorir/pydaraja/releases/tag/v0.2.0) - 2023-07-15

<small>[Compare with v0.1.2](https://github.com/raykipkorir/pydaraja/compare/v0.1.2...v0.2.0)</small>

### Features

- add transaction-status, add account balance ([3533d9f](https://github.com/raykipkorir/pydaraja/commit/3533d9f9d5f84139704ce2b719e167b67f8e6be7) by Raymond Kipkorir).

## [v0.1.2](https://github.com/raykipkorir/pydaraja/releases/tag/v0.1.2) - 2023-07-10

<small>[Compare with v0.1.1](https://github.com/raykipkorir/pydaraja/compare/v0.1.1...v0.1.2)</small>

## [v0.1.1](https://github.com/raykipkorir/pydaraja/releases/tag/v0.1.1) - 2023-07-09

<small>[Compare with v0.1.0](https://github.com/raykipkorir/pydaraja/compare/v0.1.0...v0.1.1)</small>

## [v0.1.0](https://github.com/raykipkorir/pydaraja/releases/tag/v0.1.0) - 2023-07-09

<small>[Compare with first commit](https://github.com/raykipkorir/pydaraja/compare/cdd7a650f4ae4c81f5c48a80cf90adc74e7eddd6...v0.1.0)</small>

