# SCFSim 原仓库更新包（含六张归档技术表）

本包用于原 GitHub 仓库 https://github.com/zouxuangit/scfsim。论文正文采用图 1–2 和表 1–5。其余六张表随复现 ZIP 归档，审稿人可从同一入口下载。本次更新完成了六张表的归档和公开说明，模拟结果沿用已验证的存档。

## 上传到哪里

如果此前还没有上传，将本包 `repo_files/` **里面的文件和目录**按原路径放入仓库根目录。如果已上传前一版，只更新以下三个文件：

| 仓库内路径 | 更新内容 |
|---|---|
| `docs/SCFSim_SoftwareX_Revision_Capsule.zip` | ZIP 内的 `results/manuscript_tables/SCFSim_Supplementary_Tables_Arial.docx` 收录六张完整技术表。仓库里的附件保留 ZIP 格式。 |
| `docs/SCFSim_SoftwareX_Revision_Capsule.sha256` | 与新版 ZIP 配套的 SHA-256。 |
| `docs/SOFTWAREX_REVISION.md` | 添加技术表的归档位置和内容索引。 |

`START_HERE_CN.md` 是作者用的操作说明。包中的完整仓库文档仍以提交 `96a33b8bc85331cc9fae64f7ee153fafdc3f8a0a` 为底稿。若你在此后另行编辑过相同文档，按差异合并。上传后从仓库主页进入复现说明并下载 ZIP 核对。

原 DOI `10.5281/zenodo.22147257` 用于 v0.17.0 原版源代码。论文 C3、S3 和 Data availability 通过现有 GitHub 仓库指向 `docs/SCFSim_SoftwareX_Revision_Capsule.zip`。

## 清理正文中的补充表引用

以 2026-12-07 稿件中的定位词为准。图 1、图 2 沿用上一轮提供的 Arial 图。主文表用此次另交的 Arial 版本，其中 C7、S5、表 4、表 5 注均已改为正文自足的写法。

| 原位置 | 可直接使用的调整 |
|---|---|
| §1 对照软件段最后一句 `Table S1 compares …` 和 §2.1 末尾的实体表 S1 | 删除该引用及正文中的表题、表格和表注。保留正文的命名比较，可在该段末补下一节的英文比较句。 |
| §2.1 `The worked case in Table S2 shows …` | 用 “Section 3.3 illustrates the settlement and loss entries for both contracts.” |
| §2.1 `Table S2 contrasts this rule …` | 用 “A hand-calculated two-buyer fixture contrasts this rule with an illustrative invoice allocation and verifies its implementation.” |
| §2.3 双买方测试段 | 删句末 `(Table S2)`，保留手算测试及通过结果。 |
| §3.1 主结果段 | 删 `(Table S5)`，保留 20%、25%、30% 阈值及差值。 |
| §3.3 `Table S2 supplies an independent two-buyer worked example.` | 用 “We use a hand-calculated two-buyer example to verify settlement under both contracts.” 保留后续金额和损失说明。 |
| §3.3 `Supplier-held face-value shortfalls … are reported in Table S4.` | 用下一节的英文损失比较句。适用范围仍是交付即付、所设两类合约和这些资金流口径。 |
| §3.4 `Table S3 reports changes …` 及 `Table S3 also reports …` | 先用 “We varied the opening receivables balance and the tier and timing of the scheduled defaults.” 再把后一处 “Table S3 also reports” 改为 “We also compute”。保留集合定义以及均值和敏感性数字。 |

最后搜索 `Table S1` 到 `Table S6`，确认正文及图表注已无残留引用。图表之外的独立专家审阅记录由作者核实。

### §1 比较段可补的英文

> In the documented examples, Mesa leaves the financial rules to the application. Stockpyl focuses on inventory and operational disruptions, while NetworkRiskMeasures offers configurable exposure-based propagation and runnable default-cascade examples. SCFSim combines dated trade-credit settlement, endogenous funding under two receivables contracts, separately switchable contagion channels and reproducible paired examples.

### §3.3 损失比较可换成的英文

> In the on-delivery loan scenarios, mean supplier-held face-value shortfalls were 25.84 and 27.79 model currency units in the traditional and bundled settings, respectively. Under purchases, the corresponding shortfalls were 29.63 and 29.91 for supplier-held claims and 0.38 and 3.86 for bank-held claims. These measures describe face-value shortfalls at settlement by claim owner and use a different valuation basis from bank net write-offs.

### Data availability 可直接粘贴的英文

> The original SCFSim v0.17.0 source is archived at https://doi.org/10.5281/zenodo.22147257. The revised experiment scripts, configurations, path-level results, technical tables and verification materials are available at https://github.com/zouxuangit/scfsim. The reproduction instructions are in `docs/SOFTWAREX_REVISION.md` and the files are in `docs/SCFSim_SoftwareX_Revision_Capsule.zip`. Reproduction was verified in two Linux x86-64 environments with CPython 3.12.16 and 3.11.18. Discrete outputs and paired contrasts agreed, and the largest observed numerical difference was 1.14 × 10⁻¹³ in cumulative disbursements. The verified absolute numerical tolerance was 10⁻¹⁰ in these environments.
