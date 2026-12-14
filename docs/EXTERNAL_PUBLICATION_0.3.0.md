---
title: GazeAudit 0.3.0 external publication record
description: Verification evidence for GazeAudit 0.3.0 GitHub Release, PyPI publication and archival status.
kicker: Reference · Release provenance
permalink: /docs/EXTERNAL_PUBLICATION_0.3.0.html
search_category: Reference
search_keywords: 0.3.0 release PyPI GitHub trusted publishing hash checksum Zenodo provenance publication
---

# GazeAudit 0.3.0 — external publication record

See the [machine-readable verification record](https://github.com/stefanosbalaskas/GazeAudit/blob/main/release/0.3.0-external-publication-verification.json). Source commit: `6c80b0048cf78f50bbc792ba74a8640e560e09ec`. Tag: `v0.3.0`.

## GitHub Release

Status: **published and verified**. [Official release](https://github.com/stefanosbalaskas/GazeAudit/releases/tag/v0.3.0); [publication workflow](https://github.com/stefanosbalaskas/GazeAudit/actions/runs/49269081676).

| Distribution | Bytes | SHA-256 |
|---|---:|---|
| `gazeaudit-0.3.0-py3-none-any.whl` | 226730 | `3bdbf026c53b4cbf7ac1ec3c280001ef24d331c77956ec74d0bae26c51feb8b0` |
| `gazeaudit-0.3.0.tar.gz` | 972467 | `5e55fdfe1122f92ba9ceb13933dbccefc25b4cf260bf551bcf52c8dba8239c85` |

## PyPI

Status: **published and verified**. [PyPI 0.3.0](https://pypi.org/project/gazeaudit/0.3.0/) · [Trusted Publishing workflow](https://github.com/stefanosbalaskas/GazeAudit/actions/runs/49270157182).

Both downloaded workflow archives passed ZIP CRC and SHA-256 verification; their distributions are byte-identical to each other and the qualified manifest. The [independent public-download and clean-install audit](https://github.com/stefanosbalaskas/GazeAudit/actions/runs/49270708324) passed on Python 3.10, 3.11, 3.12 and 3.13, checking public PyPI metadata and downloaded bytes, clean installation, import, exact installed version and dependency consistency.

## Zenodo

Status: `published_verified`. Version-specific DOI: **[10.5281/zenodo.25188124](https://doi.org/10.5281/zenodo.25188124)**. The automatic GitHub integration record family has concept DOI [10.5281/zenodo.22883114](https://doi.org/10.5281/zenodo.22883114). Zenodo lists Stefanos Balaskas as creator, Software as resource type, and MIT as license metadata. Public metadata and archive contents were independently checked in [workflow 49274266047](https://github.com/stefanosbalaskas/GazeAudit/actions/runs/49274266047), job 151600204366.

The archived GitHub tag ZIP contains 531 files (1385196 bytes). Its reported checksum `md5:54c1a83ffcafd79d38b71394cb000d02`, CRC and size passed; SHA-256 is `79cc792dcbc86fb93f617bf80195fbfd60cce6366b67c82eff0d1b22180811f9`. Every file matches the corresponding public GitHub tag archive by normalized path and SHA-256 (zero missing, extra or different files). This is a repository archive, **not** the qualified PyPI sdist. Third-party redistribution rights are not independently certified by this byte-level audit.

The separately planned manual sdist deposit was not needed. The v0.2.0 DOI is [10.5281/zenodo.22883115](https://doi.org/10.5281/zenodo.22883115); the earlier manual v0.1.0 DOI [10.5281/zenodo.22757340](https://doi.org/10.5281/zenodo.22757340) is not a DOI for v0.3.0.

## Scientific boundaries

GazeBase: `incomplete`; Korthals: `robust_negative`; Pedrotti/de Chambrier: `materially_fragile`. These frozen outcomes remain unchanged. The package remains Alpha. Publication is not personal author verification or approval of the proposed reporting correction.

Historical release: [0.2.0 publication record]({{ '/docs/EXTERNAL_PUBLICATION_0.2.0.html' | relative_url }}).
