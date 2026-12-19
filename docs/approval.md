# Owner approval — 2026-12-19

Approved design candidate: b5d5754aefc77cc149072155130dccbc3e076e4f.
Owner expressly approved the architecture, product direction, Python/FastAPI, bounded Google Drive document formats/direct-user ACLs, permission-aware retrieval, and W0 followed by full dependency-ordered implementation. No routine checkpoint approvals. External Drive account configuration, paid inference and cloud deployment remain deferred; zero infrastructure expenditure.

Binding refinements: test actual local embedding and generation compatibility early; generation model is a candidate, stronger freely available local model permitted if hardware and measured quality justify it. Genuine lexical + semantic retrieval, pre-context authorization, citations, abstention, ACL and deletion sync required. Freeze dataset before tuning; retain negatives; report actual grounding/retrieval/latency/tokens. Deterministic simulations verify security separately from real-model quality. Complete connected Ask, Library, History, evidence and source operations. No group inheritance, enterprise identity platform, multiple providers or general knowledge platform. Add complexity only when necessary.

Independent review and authorized merge requirements unchanged. Approval is for design and implementation authority, not code review, merge or release. Design PR remains unmerged; implementation branch based on approved design + this record. All actual results remain pending until verified.
