# What could back a general troubleshooting Track?

Research for [issue #2](https://github.com/omegamormegil/k8s-training-game/issues/2): a Track
about general troubleshooting, not tied to Kubernetes. The CKA and CKAD Tracks follow the CNCF
curricula. This note asks whether a certification, or a published list of exam objectives,
covers general troubleshooting skill in the same way, so the new Track can follow it.

All sources were accessed on **2026-12-09**. Every claim links to the body that owns it.
Nothing here is legal advice.

## Short answer

**No dedicated, vendor-neutral troubleshooting certification with open, hands-on objectives
exists.** The nearest things are:

- **CompTIA's troubleshooting methodology.** It is a tested objective in Network+ (N10-009,
  objective 5.1) and Server+ (SK0-005, objective 4.1). It is printed as untested context in A+
  (220-1201) and in the Server+ SK0-006 draft. The objectives documents are free to download,
  but they say "Reproduction or dissemination prohibited".
- **Exams with large troubleshooting domains**: Linux+ XK0-006 (22%), Server+ SK0-005 (28%),
  Network+ N10-009 (24%), and LFCS (troubleshooting spread across its domains). These give
  scenarios for Exercises, not a method.
- **Methods without an open exam**: Kepner-Tregoe Problem Analysis (proprietary paid training,
  with badges), Google's SRE "Effective Troubleshooting" chapter (CC BY-NC-ND book), and
  Brendan Gregg's USE method (free on his site). ITIL 4 Problem Management is a 20-question
  multiple-choice exam about running a process, not about diagnosis.
- **Dedicated troubleshooting exams that are retired or narrow**: Cisco's TSHOOT (300-135) was
  retired on 2020-02-23. CWNP's CWAP covers Wi-Fi analysis and troubleshooting only.

**Recommendation:** make it a Track that does **not** follow an exam (`follows_exam: false`),
which [GLOSSARY.md](../../GLOSSARY.md) already allows ("a skill area that isn't an exam, such as
troubleshooting"). Use a **methodology spine**: the steps CompTIA and Google SRE share, with
Gregg's USE method for performance. Draw the **Exercise scenarios** from LFCS (same Linux
Foundation family, command-line and performance-based) and from the symptom lists in Linux+
domain 5. Details and candidate Competencies are at the end.

## How the CKA Track handles licensing, for comparison

- The CNCF curriculum repo states: "The Curriculum is available under the CC-BY 4.0+ License."
  It contains `CKA_Curriculum_v1.37.pdf` and `CKAD_Curriculum_v1.37.pdf`.
  ([cncf/curriculum](https://github.com/cncf/curriculum))
- So the CKA and CKAD objective text is openly licensed. Even so, the repo's habit is to
  paraphrase objectives as Competency titles. None of the candidates below has a licence that
  generous, so paraphrasing is the only safe option for them.
- US copyright does not extend to "any idea, procedure, process, system, method of operation,
  concept, principle, or discovery" ([17 U.S.C. § 102(b)](https://www.law.cornell.edu/uscode/text/17/102)).
  A troubleshooting *method* (its steps and ideas) can be taught in our own words. The
  *wording* of an objectives document or a book cannot be copied.
- The repo has no `LICENSE` file at the moment (checked in the working tree), so "open source"
  here means the content is public on GitHub. Choosing a licence would not change any of the
  conclusions below.

## Candidates

### CompTIA troubleshooting methodology (A+, Network+, Server+)

**What it covers.** A seven-step process. CompTIA's own blog gives it as: identify the problem;
establish a theory of probable cause; test the theory to determine the cause; establish a plan of
action to resolve the problem and identify potential effects; implement the solution or escalate
as necessary; verify full system functionality and, if applicable, implement preventive measures;
document findings, actions, outcomes and lessons learned. The author says nearly every CompTIA
certification has a troubleshooting methodology objective.
([CompTIA blog, D. M. Garn, 2024-12-18](https://www.comptia.org/en-us/blog/use-a-troubleshooting-methodology-for-more-efficient-it-support/))

Where it shows up in official objectives:

- **Network+ N10-009** (objectives v6.0): domain 5.0 Network Troubleshooting is 24%. Objective
  5.1 is "Explain the troubleshooting methodology". Its sub-points include gathering information,
  asking users, determining whether anything has changed, duplicating the problem, questioning
  the obvious, top-to-bottom / bottom-to-top OSI, divide and conquer, and establishing a new
  theory or escalating if the first one is not confirmed.
  ([N10-009 objectives PDF](https://lecbyo.files.cmp.optimizely.com/download/35a7403ab73211ef9dcda6f347fbf652))
- **Server+ SK0-005** (objectives v7.0): domain 4.0 Troubleshooting is 28%. Objective 4.1
  "Explain the troubleshooting theory and methodology" adds steps that are useful to us: replicate
  the problem, back up before making changes, look for a common element behind several problems,
  "make one change at a time", reverse a change that did not help, and perform a root cause
  analysis. Objectives 4.2–4.6 cover hardware, storage, OS and software, network connectivity,
  and security problems.
  ([SK0-005 objectives PDF](https://lecbyo.files.cmp.optimizely.com/download/1eba6d54bef111ef9480da43816a42bf))
- **A+ 220-1201** (Core 1, objectives v4.0): the methodology is printed but is **not** a formal
  objective. The document says it was decided "to not include it in the exam", and that it
  "does not constitute a formal objective". Domain 5.0 Hardware and Network Troubleshooting is
  28%.
  ([220-1201 objectives PDF](https://lecbyo.files.cmp.optimizely.com/download/34be017cb73211ef8985a6f347fbf652))
- **Server+ SK0-006** (draft v1.1, 2026): same wording as A+. The methodology is shown as
  context but not tested. Troubleshooting is merged into "5.0 Performance Management and
  Troubleshooting", with weights still to be decided.
  ([SK0-006 draft PDF](https://lecbyo.files.cmp.optimizely.com/download/2e207850427211f1abc19eb7e6cccd2a))

**Published and free?** Yes. The PDFs download without a login.

**Licence.** Every PDF carries "Copyright © … CompTIA … All rights reserved" and "Reproduction or
dissemination prohibited without the written consent of CompTIA, Inc." (the footer of each PDF
above). Do not copy objective wording. Naming the steps in our own words, and saying the Track
"follows the common troubleshooting cycle", is fine under § 102(b).

**Fit for a sandbox game.** The steps themselves are mostly thinking and talking (questioning
users, documenting). They cannot be checked from a machine's final state. They work well as the
**Hint ladder's Concept level** and as the order a Competency teaches things in. They do not work
as checks on their own.

**Verdict:** the best-known, vendor-neutral, *named* methodology. Use it as the spine, in our
own words. It is not a certification you could "follow" the way CKA is followed.

### CompTIA Linux+ XK0-006

**What it covers.** Domain 5.0 Troubleshooting is 22%, the second-largest domain. Its objectives
cover hardware, storage and OS issues (5.1), networking (5.2), security (5.3) and performance
(5.4). The bullet lists read like a catalogue of ready-made Exercises: filesystem full, inode
exhaustion, filesystem will not mount, systemd unit failures, PATH misconfiguration, killed or
unresponsive processes, memory leaks, quota issues; misconfigured firewalls, DNS, routing and
gateway, IP conflicts, MTU mismatch; SELinux contexts and booleans, file permissions and ACLs,
certificate issues, misconfigured package repositories; swapping, OOM, high load, high I/O wait,
blocked processes. The questions are "Multiple-choice and performance-based". **No methodology
objective appears in Linux+.**
([XK0-006 objectives v5.0 PDF](https://lecbyo.files.cmp.optimizely.com/download/90b9ac985c0e11f0b004a2a93c999a21),
[v3.0 PDF](https://lecbyo.files.cmp.optimizely.com/download/4ae79a48529711f08baa4a1390fb0d85))

**Published and free?** Yes. **Licence:** same CompTIA "reproduction prohibited" notice.

**Fit.** Very good for scenarios. Most items can be broken in a Linux container or VM and then
checked from its state. Hardware items (server not turning on, link negotiation, GRUB, kernel
panic) need a real VM, or cannot be done at all.

**Verdict:** the best *symptom catalogue*. Use it as inspiration for Exercises, not as the
Track's structure.

### Linux Foundation LFCS

**What it covers.** Five domains: Operations Deployment 25%, Networking 25%, Storage 20%,
Essential Commands 20%, Users and Groups 10%. Troubleshooting is not a domain of its own. It runs
through competencies such as "Diagnose and manage processes and services", "Recover from
hardware, OS, or filesystem failures", "Monitor and troubleshoot networking", "Create, manage,
and troubleshoot filesystems", "Create, configure, and troubleshoot services", "Monitor and
troubleshoot system performance and services", and "Troubleshoot disk space issues". The exam is
"an online, proctored, performance-based test that requires solving multiple issues from a
command line running Linux".
([LFCS page](https://training.linuxfoundation.org/certification/linux-foundation-certified-sysadmin-lfcs/))

**Published and free?** Yes, on the certification page.

**Licence.** No open licence was found. Unlike the CNCF curricula, it is not in a CC-BY repo.
The LF candidate agreement calls exam materials "proprietary, confidential and copyrighted"
([LF Certification and Confidentiality Agreement](https://docs.linuxfoundation.org/tc-docs/certification/lf-cert-agreement)).
That covers the exam itself, not the public competency list, but treat the list as all rights
reserved and paraphrase it.

**Fit.** Its exam format is the closest of any candidate to the game: hands-on, at a shell,
graded on outcome. It is also the same family as the CKA and CKAD the game already follows.

**Verdict:** the best *hands-on* source of Linux troubleshooting Competencies. But it is an
administration exam with troubleshooting mixed in, not a troubleshooting exam, and it has no
method.

### LPI (Linux Essentials, LPIC-1, LPIC-2)

- **LPIC-1 v5.0** touches troubleshooting only in passing: checking boot events in logs (101.2),
  repairing simple filesystem problems (104.2), system logging (108.2), "Basic network
  troubleshooting" (109.3), and debugging name resolution (109.4).
  ([LPIC-1 Objectives V5.0](https://wiki.lpi.org/wiki/LPIC-1_Objectives_V5.0))
- **LPIC-2 exam 201** (v4.5) has more: 200.1 "Measure and Troubleshoot Resource Usage" (CPU,
  memory, disk I/O, network I/O, matching symptoms to problems, finding bottlenecks), 201.3 kernel
  runtime management and troubleshooting, 202.2 system recovery (GRUB, rescue and emergency
  targets), and 205.3 troubleshooting network issues.
  ([Exam 201 objectives](https://www.lpi.org/our-certifications/exam-201-objectives/))
- **Linux Essentials** is introductory and has no troubleshooting objective.
  ([Linux Essentials Objectives V2.0](https://wiki.lpi.org/wiki/Linux_Essentials_Objectives_V2.0))
- **Licence.** lpi.org pages carry "© Copyright 1999-2026 Linux Professional Institute Inc. All
  rights reserved." The wiki pages show no licence. LPI's separate Learning Materials are CC
  BY-NC-ND 4.0 ([learning.lpi.org 102-500](https://learning.lpi.org/en/learning-materials/102-500)).
- **Fit.** LPI exams are multiple-choice, so their objectives are knowledge topics rather than
  tasks. LPIC-2 200.1 is a good match for a performance Competency.

**Verdict:** a useful cross-check, especially LPIC-2 topic 200. It is not a basis on its own.

### Red Hat RHCSA (EX200) and RHCE

- **RHCSA** is based on RHEL 10 and is "a hands-on, practical exam". Its troubleshooting-related
  objectives include interrupting the boot process to gain access to a system, booting into
  targets, identifying CPU- and memory-intensive processes and killing them, locating and
  interpreting logs and journals, and "Diagnose and correct file permission problems". There is
  no troubleshooting section or method.
  ([EX200 page](https://www.redhat.com/en/services/training/ex200-red-hat-certified-system-administrator-rhcsa-exam))
- **RHCE** (EX294) is about Ansible automation, so it is out of scope.
- **Licence:** "© 2026 Red Hat". All rights reserved by default. **Fit:** a good format, but a
  RHEL-specific product.

**Verdict:** confirms which Linux skills are worth Exercises. Not a basis.

### Kepner-Tregoe Problem Analysis

**What it covers.** KT names five rational processes: Situation Appraisal, Problem Analysis,
Decision Analysis, Potential Problem Analysis and Potential Opportunity Analysis. Problem
Analysis treats "a problem is a deviation from expected performance or conditions, where the
cause is unknown". It has four steps: describe the problem, identify possible causes, evaluate
possible causes against the full problem specification, and confirm the true cause.
([KT method page](https://kepner-tregoe.com/the-kepner-tregoe-method-a-structured-approach-to-problem-solving-and-decision-making/))
The IS/IS NOT table is the first step's tool. Comparing what is affected with what could be
affected but is not points to distinctions and changes.
([KT: How 5 Whys and Fishbone relate to KT Problem Analysis](https://kepner-tregoe.com/blogs/how-5-whys-and-fishbone-diagrams-relate-to-kt-problem-analysis/))

**Certification?** Not a public exam. The Problem Solving & Decision Making workshop is paid
(for example, 2,295 USD per seat) and gives "a certificate of completion" and a KT Foundations
Badge.
([KT PSDM training](https://kepner-tregoe.com/training/problem-solving-decision-making/))
Badges are given for finishing a learning path, passing a certification exam, or reaching a KT
qualification. No public objectives list exists.
([KT Problem Analysis learning path badge](https://kepner-tregoe.com/badges/kt-problem-analysis-learning-path))

**Licence.** "© 2023 - 2026 Kepner-Tregoe, Inc. All Rights Reserved." The material is
proprietary training. The *idea* of comparing what is affected against what is not is a method
we can teach (§ 102(b)). Do not use KT's names, worksheets or branding.

**Fit.** The IS/IS NOT idea fits the game well. An Exercise can break one of three similar
services, and the learner must find the one difference. Checking it is easy: did they fix the
right one, or write its name to an answer file?

**Verdict:** a strong *technique* to teach without naming it. Not a basis: no open objectives,
and the training is paid.

### ITIL 4 Practitioner: Problem Management

- PeopleCert's exam is 20 multiple-choice questions in 30 minutes, closed book, with a 65% pass
  mark. It needs ITIL Foundation (or similar) and accredited training. Its outcomes are about
  running the *practice*: its purpose and concepts, success factors, metrics, roles, tools,
  suppliers and the capability model.
  ([PeopleCert: ITIL 4 Practitioner: Problem Management](https://www.peoplecert.org/browse-certifications/it-governance-and-service-management/ITIL-1/itil4-practices-problem-management-3688))
- PeopleCert lists the guidance as a paid eBook and learning kit. We found no free syllabus. The
  candidate syllabus link in search results returned an error when fetched.
- **Fit:** poor. It is organisational process (known errors, workarounds, governance), not
  diagnosis at a shell.

**Verdict:** not a basis. At most, it gives the vocabulary of a *problem* (the unknown cause)
versus an *incident* (the outage).

### Google SRE: "Effective Troubleshooting" chapter

**What it covers.** It describes troubleshooting as the hypothetico-deductive method: "we
iteratively hypothesize potential causes for the failure and try to test those hypotheses". The
stages are problem report, triage ("Stopping the bleeding should be your first priority"),
examine, diagnose, test and treat, and cure. Techniques: simplify and reduce, divide and conquer
or bisection, asking *what*, *where* and *why*, and "what touched it last". Pitfalls: irrelevant
symptoms, improbable theories, spurious correlations ("think of horses not zebras").
([SRE book, ch. 12](https://sre.google/sre-book/effective-troubleshooting/))

**Certification?** None from Google. The DevOps Institute / PeopleCert **SRE Foundation** is a
knowledge exam at Bloom levels 1–2. Its modules cover SLOs, error budgets, toil, automation,
anti-fragility and organisational impact. It mentions incident response only as a term, and has
no troubleshooting module.
([SREF v1.0 Exam Study Guide](https://www.devopsinstitute.com/wp-content/uploads/2020/10/SREF-v1.0-Exam-Study-Guide_15OCT2020.pdf))

**Licence.** "Copyright © 2017 Google, Inc. … Licensed under CC BY-NC-ND 4.0" (chapter
footer). NoDerivatives means we must not adapt its text. Teaching the ideas in our own words,
and linking to the chapter as further reading, is fine.

**Fit.** Very good as method. "Stop the bleeding, then find the cause" and "what changed last?"
both make natural Exercises. For example, recent changes are planted in the sandbox, and the
check is that the service is back up.

**Verdict:** the best *free, authoritative* statement of the method, and closer to how working
engineers troubleshoot than CompTIA's help-desk framing. Use it with CompTIA as the spine.

### Brendan Gregg: USE method and Linux checklists

- **USE**: "For every resource, check utilization, saturation, and errors". Utilization is "the
  average time that the resource was busy servicing work". Saturation is "the degree to which the
  resource has extra work which it can't service, often queued". Errors is "the count of error
  events".
  ([USE Method](https://www.brendangregg.com/usemethod.html), last updated 2017-08-24)
- The **Linux checklist** maps CPU, memory, network interfaces, storage I/O and capacity, and
  software resources (file descriptors, task limits) to tools such as `vmstat`, `mpstat`, `sar`,
  `iostat`, `free`, `pidstat` and `ip`.
  ([USE Linux checklist](https://www.brendangregg.com/USEmethod/use-linux.html), 2013-09-29)
- The **methodology page** lists anti-methods (streetlight, random change, blame-someone-else)
  and methods such as the Problem Statement questions ("What has changed recently?", "Has this
  system ever performed well?"), drill-down, workload characterization and by-layer.
  ([Performance analysis methodology](https://www.brendangregg.com/methodology.html), 2025-01-23)
- **Certification:** none. **Licence:** the pages show no licence, so they are all rights
  reserved by default. The method can be taught in our own words.
- **Fit:** excellent for a performance Competency. Planted CPU hogs, memory pressure, disk-full
  and file-descriptor exhaustion can be found with standard tools and checked from the state
  afterwards.

**Verdict:** the performance part of the spine.

### Dedicated troubleshooting certifications: what exists

- **Cisco 300-135 TSHOOT** (CCNP Routing and Switching) was a whole exam of trouble tickets. It
  was retired on **2020-02-23**
  ([Cisco retired exams](https://www.cisco.com/site/us/en/learn/training-certifications/exams/retired.html)).
  Cisco says its troubleshooting tasks moved into ENARSI
  ([Cisco blog](https://blogs.cisco.com/learning/learn-to-troubleshoot-like-a-pro-on-cisco-u)).
  It was vendor-specific and is now gone.
- **CWNP CWAP-405** covers "Spectrum Analysis and Troubleshooting" and "Protocol Analysis and
  Troubleshooting" for 802.11 only. It is multiple choice.
  ([CWAP](https://www.cwnp.com/certifications/cwap))
- A broad search for a vendor-neutral "certified troubleshooter" credential found only training
  providers repeating CompTIA's steps. We found no body that certifies general troubleshooting
  skill.

## Comparison

| Candidate | Troubleshooting content | Objectives free to read | Reuse of text | Hands-on fit | Verdict |
|---|---|---|---|---|---|
| CNCF CKA/CKAD (baseline) | 30% Troubleshooting domain (CKA) | Yes | CC-BY 4.0 | Exam is hands-on | Existing Tracks |
| CompTIA methodology (N+ 5.1, Server+ 4.1) | 7-step method | Yes | Reproduction prohibited | Steps are not state-checkable | **Spine** (paraphrased) |
| CompTIA Linux+ XK0-006 | 22% domain, long symptom lists | Yes | Reproduction prohibited | Good (container/VM) | **Scenario source** |
| LFCS | Spread across 5 domains | Yes | All rights reserved | Excellent (shell, outcome-graded) | **Scenario source** |
| LPIC-1/2 | LPIC-2 topic 200, 202.2, 205.3 | Yes | All rights reserved | Topics only | Cross-check |
| RHCSA | A few objectives | Yes | All rights reserved | Excellent, RHEL-specific | Cross-check |
| Kepner-Tregoe PA | 4-step method, IS/IS NOT | No (paid course) | Proprietary | Technique fits | Teach the idea only |
| ITIL 4 Problem Mgmt | Process governance | Paid guide | Proprietary | Poor | Not a basis |
| Google SRE ch. 12 | Method and pitfalls | Yes | CC BY-NC-ND | Ideas fit | **Spine** (paraphrased) |
| Gregg USE method | Performance method | Yes | All rights reserved (default) | Excellent | **Performance part of spine** |
| SRE Foundation | None (concepts only) | Yes | DevOps Institute © | Poor | Not a basis |
| Cisco TSHOOT / CWAP | Network / Wi-Fi | Retired / Yes | Vendor © | Not Linux | Not a basis |

## Recommendation

1. **Do not claim the Track follows a certification.** None fits. Set `follows_exam: false` and
   leave out exam weights. The glossary already describes this case.
2. **Spine: one troubleshooting cycle, in our own words.** It combines what CompTIA (Network+
   5.1, Server+ 4.1) and Google SRE ch. 12 agree on: define the symptom, stop the bleeding,
   gather evidence, form and test one theory at a time, fix with one change at a time, verify,
   and prevent recurrence. Two techniques ride on it: KT-style "is / is not" comparison (unnamed)
   and Gregg's USE checklist for performance. Link to the SRE chapter and USE pages as further
   reading. Do not quote them.
3. **Exercises: LFCS competencies plus Linux+ domain 5 symptoms.** Use the ones that can be
   broken in a sandbox and checked from its state afterwards. Mention in the Track description
   that this Track is also good practice for LFCS, as a nod to the LF family the game already
   follows.
4. **Sandbox.** The game already has a cluster and a `command_output_contains` check. A likely
   approach is to run each Exercise's broken system as a Pod in `game-lab`, set it up with
   `kubectl exec`, and check it with `kubectl exec … -- <command>`. That needs no new engine and
   keeps the Track content-only, as [#8](https://github.com/omegamormegil/k8s-training-game/issues/8)
   intends. Limits to design around: systemd, SELinux, firewall rules (`NET_ADMIN`) and boot or
   GRUB problems do not work in a plain container. Skip them, or use a privileged or
   systemd-enabled image. *This is a design suggestion; it was not tested.*
5. **Checking the method, not just the fix.** Where the method itself is the skill (finding the
   cause before fixing it), ask the learner to write the cause to a file, such as the culprit PID,
   unit or host, and check that file as well as the repaired state.

### Candidate Competencies (titles paraphrased; no source wording)

1. **Pin down the symptom and what changed.** Reproduce the failure, separate what is broken
   from what works, and find recent changes. *Exercise ideas:* three similar services where only
   one fails, and the learner names the difference. A config file changed "last night", found
   with `ls -lt`, the journal, or package history.
2. **Read the evidence: logs, exit codes and error messages.** *Exercise ideas:* a service that
   exits on start, with the cause in `journalctl` or the app log. A script that fails because of
   PATH or a missing library.
3. **Find resource bottlenecks with utilization, saturation and errors.** *Exercise ideas:* a
   runaway CPU process, memory pressure or OOM kills, a full disk versus inode exhaustion, and
   exhausted file descriptors. The learner records the culprit and then relieves it.
4. **Trace a network path layer by layer.** *Exercise ideas:* a broken `/etc/resolv.conf`, a
   wrong default route, a service bound to localhost only, a port already in use, or a TLS
   certificate that has expired or does not match the name.
5. **Fix access and permission failures.** *Exercise ideas:* wrong owner or mode, a missing
   execute bit on a directory, an ACL denying a user, or a quota or `ulimit` hit.
6. **Stop the bleeding, then fix, verify and prevent.** *Exercise ideas:* first restore service
   with a workaround, such as rolling back a config or freeing disk space, then apply the real
   fix and add a guard, such as log rotation or a resource limit. The checks confirm both the
   service and the guard.

Competencies 1 and 6 carry the method. Competencies 2–5 apply it to a specific area, which
follows the Domain → Competency split the existing Tracks use. A natural Domain grouping is
"Method" (1, 6) and "Systems" (2–5), or one Domain per area if the Track grows.
