# The licences of the drafters

Read on 1 January 2027, before any weight was loaded: on Hugging Face, the card and the `LICENSE` file at the exact
revision; on the Mac Studio, the licence layer of the engine's own copy. Lot 04 reads the same for its teachers; the
workshop's reading of 30 December 2026 gives the same revisions and the same hashes. The weights are the ones the engine
of the Mac AI server lists (`127.0.0.1:11435`, Ollama 0.40.26): none was downloaded.

| Role | Name in the engine, digest | Publisher's weight and revision | Licence | `LICENSE`, SHA-256 |
| --- | --- | --- | --- | --- |
| Drafter, `coder-xl` | `qwen4:35b-a3b`, `a6ea9e374c390469…` | `Qwen/Qwen4-35B-A3B`, `849378c8db0d4537b7c6731738147378729d8920` | Apache 2.0, « Copyright 2026 Alibaba Cloud » | `bbedc3fda3305820…` |
| The draft model in the same tag | the same | `RadixArk/Qwen4-35B-A3B-Dflash2`, `162f0a55c9d0649a91eaf7d4514df15f6c5c95c8` | Apache 2.0, « Copyright 2026 RadixArk » | `233865af62bb52d7…` |
| Reviewer, `coder-large` | `coder-large:27b`, `2184a0c28fa38640…` | `Qwen/Qwen3.6-27B`, `1cda14dd71a3f47115850eb790f416f165da1cb5` | Apache 2.0, « Copyright 2026 Alibaba Cloud » | `50cbab8a892c5f29…` |

**The right to use their output in a training set.** Apache 2.0 sets no condition on what the work writes. None of the three cards
holds a restriction: searched in each, without a match: prohibit, must not, may not, acceptable use, usage policy, non-commercial,
research only, distil, terms of use, agreement. The three repositories ask for no agreement (`gated: false`). The weights
run from their files on the owner's machine: no hosted service, so none of its terms. This is a reading, not a lawyer's opinion.

**What ties the engine's copies to these revisions:** the licence layer of `coder-large:27b` has the same SHA-256 as the publisher's
file; its revision is the one the server recorded. The layer of `qwen4:35b-a3b` holds the Apache text and a notice that names
the publisher's page. The weights' own bytes were not compared with the publisher's.

**Not a source of text:** `nomic-embed-text` (Apache 2.0 in its layer) only measures how close two tasks are.
