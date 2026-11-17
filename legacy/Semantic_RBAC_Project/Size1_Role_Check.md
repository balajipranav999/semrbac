# Size-1 Role Sanity Check — Does the holder population back up the claim?

Every mined 1-permission role claims a "Best GT Match" by Jaccard similarity. But Jaccard only
measures permission-set overlap — it says nothing about whether the actual people holding that
one permission are the people you'd expect to hold that GT role. This check goes back to the raw
UPA data (`Azure_Permission_Assignment.csv` + `Azure_User_Assignment.csv`, 671 users) for all 21
unique permissions behind the Standard- and Global-mined 1-permission roles, and asks: **of the
users who actually hold this permission, what fraction are actually assigned the claimed GT
role?** That fraction (`% are that role`) is a much stronger "does this make sense" signal than
Jaccard alone — a permission can have a tiny Jaccard purely because its best-matching GT role is
huge (e.g. 97 permissions), while still being held by a population that is 100% that role.

**Verdict key:**
- **Makes sense** — most/all holders are genuinely the claimed role (or an exact Jaccard=1.0 match).
- **Borderline** — roughly half of holders are the claimed role; a real pattern, diluted by others.
- **Doesn't make sense** — holders are scattered across unrelated roles; the Jaccard match is coincidental, not functional.

## Sorted table (makes sense → doesn't make sense)

| Permission | Miner(s) | Claimed Best GT Match | Jaccard | Holders (n / % of 671) | % of holders who ARE that role | Verdict |
|---|---|---|---|---|---|---|
| `microsoft.azure.devOps/allEntities/allTasks` | Standard + Global | Azure DevOps Administrator | 1.0 (exact) | 4 (0.6%) | 100% | **Makes sense** — exact match, genuine niche admin role |
| `microsoft.directory/servicePrincipals/synchronization.customSecurityAttributes/schema/read` | Standard + Global | Attribute Provisioning Reader | 1.0 (exact) | 4 (0.6%) | 100% | **Makes sense** — exact match, genuine niche admin role |
| `microsoft.directory/groups/allProperties/read` | Standard + Global | Global Reader | 0.0103 | 96 (14.3%) | 100% | **Makes sense** — every holder is a Global Reader; tiny Jaccard is just because Global Reader has 97 permissions |
| `microsoft.directory/contacts/standard/read` | Standard + Global | Exchange Administrator | 0.04 | 32 (4.8%) | 93.8% | **Makes sense** — tightly tied to actual Exchange Administrator population |
| `microsoft.directory/contacts/memberOf/read` | Global only | Exchange Administrator | 0.04 | 32 (4.8%) | 93.8% | **Makes sense** — same Exchange Administrator cohort as above |
| `microsoft.directory/contacts/basic/update` | Standard + Global | Intune Administrator | 0.0263 | 348 (51.9%) | 95.4% | **Makes sense** — high prevalence reflects that Intune Administrator is itself a huge, dominant role in this dataset (213 users), not noise |
| `microsoft.directory/users/convertExternalToInternalMemberUser` | Standard + Global | User Administrator | 0.0182 | 26 (3.9%) | 76.9% | **Makes sense** — real majority tie to User Administrator |
| `microsoft.directory/cloudAppSecurity/allProperties/allTasks` | Standard + Global | Cloud App Security Administrator | 0.5 | 30 (4.5%) | 50.0% | **Borderline** — real cluster exists, diluted by unrelated admins who also hold it |
| `microsoft.directory/users/authorizationInfo/update` | Standard + Global | Privileged Authentication Administrator | 0.05 | 8 (1.2%) | 50.0% | **Borderline** — small sample, half genuinely that role |
| `microsoft.directory/users/invalidateAllRefreshTokens` | Standard + Global | Helpdesk Administrator | 0.1111 | 24 (3.6%) | 4.2% | **Doesn't make sense** — holders scattered across 22 distinct role combos, mostly Teams/Skype admins |
| `microsoft.directory/oAuth2PermissionGrants/allProperties/allTasks` | Standard + Global | Privileged Role Administrator | 0.0357 | 57 (8.5%) | 5.3% | **Doesn't make sense** — dominant real cohort is Application+Fabric Administrator, not the claimed match |
| `microsoft.directory/servicePrincipals/appRoleAssignedTo/update` | Standard + Global | Identity Governance Administrator | 0.1 | 56 (8.3%) | 0% | **Doesn't make sense** — zero holders are the claimed role |
| `microsoft.directory/servicePrincipals/synchronization/standard/read` | Standard + Global | Cloud Application Administrator | 0.0167 | 134 (20.0%) | 1.5% | **Doesn't make sense** — scattered across 54 distinct combos |
| `microsoft.directory/applicationPolicies/standard/read` | Standard + Global | Global Secure Access Administrator | 0.05 | 39 (5.8%) | 0% | **Doesn't make sense** — zero holders are the claimed role |
| `microsoft.azure.serviceHealth/allEntities/allTasks` | Standard + Global | Desktop Analytics Administrator | 0.25 | 411 (61.3%) | 0.7% | **Doesn't make sense** — near-universal baseline permission, claimed match is coincidental |
| `microsoft.office365.messageCenter/messages/read` | Standard + Global | Message Center Reader | 0.5 | 105 (15.6%) | 0% | **Doesn't make sense** — zero holders are the claimed role; 50 distinct combos |
| `microsoft.office365.protectionCenter/attackSimulator/reports/allProperties/read` | Standard + Global | Attack Payload Author | 0.5 | 131 (19.5%) | 0% | **Doesn't make sense** — real underlying pattern is Security Reader-family usage, not the claimed match |
| `microsoft.office365.supportTickets/allEntities/allTasks` | Standard + Global | Domain Name Administrator | 0.3333 | 562 (83.8%) | 0% | **Doesn't make sense** — near-universal baseline permission |
| `microsoft.office365.organizationalMessages/allEntities/allProperties/read` | Standard + Global | Organizational Messages Approver | 0.3333 | 411 (61.3%) | 0% | **Doesn't make sense** — near-universal baseline permission |
| `microsoft.directory/groups/hiddenMembers/read` | Global only | Yammer Administrator | 0.0667 | 379 (56.5%) | 0% | **Doesn't make sense** — near-universal baseline permission |
| `microsoft.office365.webPortal/allEntities/standard/read` | Standard + Global | Cloud App Security Administrator | 0.5 | 659 (98.2%) | 2.3% | **Doesn't make sense** — held by 98% of all users; a true baseline permission, not a distinguishing role |

## Summary

- **Makes sense: 7 of 21** — 2 exact Jaccard=1.0 matches, plus 5 where most/all actual holders are the claimed GT role (the low Jaccard in some of these is simply because the GT role itself is large, e.g. Global Reader at 97 permissions or Intune Administrator at 213 holders).
- **Borderline: 2 of 21** — a genuine cluster exists but is diluted by unrelated holders.
- **Doesn't make sense: 12 of 21** — the claimed "Best GT Match" is coincidental, not functional. Several of these (`webPortal/allEntities/standard/read` at 98.2% of all users, `supportTickets/allEntities/allTasks` at 83.8%, `serviceHealth` and `organizationalMessages` at 61.3%, `groups/hiddenMembers/read` at 56.5%) are **near-universal baseline permissions** that almost everyone holds regardless of role — these are the opposite of a "niche fragment," they're generic/boilerplate access that FastMiner picks up as the lone common ground between any two dissimilar users.

**Key takeaway:** Jaccard alone is not a reliable signal for whether a 1-permission mined role "makes sense." The permission's actual holder population is — and by that measure, only about a third (9/21, counting Borderline as a partial yes) of these singleton roles reflect anything real, while the majority are either coincidental low-Jaccard matches to an unrelated small GT role, or universal baseline permissions that shouldn't be treated as a distinguishing role at all.
