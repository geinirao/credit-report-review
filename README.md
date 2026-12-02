# credit-report-review · 征信报告复核

> Turn a credit report (personal / business / public credit info) into **verifiable facts + what a human must verify + what's still missing**, delivered as a self-contained HTML report.
> No credit decisions, no risk scores, no funding advice — a human always decides.

把一份**个人信用报告 / 企业信用报告 / 公共信用信息报告**，读成

> **能核到的事实 + 必须人核的事项 + 还缺什么材料**

并输出一份**自包含 HTML 报告**（浏览器直接看、可打印成 PDF、可截图发微信）。

**不给授信结论、不给风险等级评分、不给融资建议。** 判断能不能做，永远由人下。

![示例报告](references/%e7%a4%ba%e4%be%8b-%e4%b8%aa%e4%ba%ba%e5%be%81%e4%bf%a1-%e9%a2%84%e8%a7%88.png)

<sub>↑ 示例报告（虚构数据）· 手机宽度效果见 [references/示例-个人征信-手机.png](references/%e7%a4%ba%e4%be%8b-%e4%b8%aa%e4%ba%ba%e5%be%81%e4%bf%a1-%e6%89%8b%e6%9c%ba.png)</sub>

---

## 30 秒看到效果

```bash
git clone https://github.com/geinirao/credit-report-review.git
```

然后用浏览器直接打开 `references/示例-个人征信.html` —— 这就是成品长什么样，不用装任何东西。

---

## 为什么需要它

征信报告最容易被读坏的两个地方：

1. **读错数**——把截图缩略图直接看，三位数和五位数、`0` 和 `8`、`1` 和 `7` 全会看串。实测一份 22 页扫描件，目视整页时贷款明细读错 9 处、余额加错 4 笔；后来一次实测里，`53,332` 被读成 `33,332`，差 2 万，靠"总和对不上"才暴露。
2. **口径混算**——把外币卡折成人民币并进去、把大额分期算进使用率、把「担保资格审查」当成「对外担保」、把贷款算成「使用率」。

这个技能把这两件事变成硬约束：**图片必须本机 OCR + 目视双读，两读一致才写；每个合计必须写出算式。**

---

## 安装

技能就是一个目录 + 一个 `SKILL.md`。放进你的 skills 目录即可：

```bash
# Windows（Codex / DSH 默认位置）
git clone https://github.com/geinirao/credit-report-review.git "$env:USERPROFILE\.agents\skills\credit-report-review"

# macOS / Linux
git clone https://github.com/geinirao/credit-report-review.git ~/.agents/skills/credit-report-review
```

依赖（按需）：

```bash
# 读 PDF 文字层
pip install pdfplumber

# 读图片 / 扫描件（本机 OCR，可选；不装就走纯目视）
pip install rapidocr_onnxruntime pillow

# 生成报告截图需要 Chrome（脚本会自动找常见安装位置，也可用 CHROME_PATH 指定）
```

脚本还支持用环境变量指向已有的依赖目录：

| 变量 | 用途 |
|---|---|
| `OCR_RUNTIME` | rapidocr 所在目录（不想 pip 安装时用） |
| `CHROME_PATH` | 浏览器可执行文件路径 |

---

## 用法

直接说人话即可触发：

- 「看下这份征信」「这户负债怎么样」「征信里有什么问题」
- 「帮我复核征信」「这户能不能往下走」
- 发来 PDF / 截图 / 长图 / 拍照

或者手动跑三个脚本：

```bash
# ① 图片 → 逐行文本（本机 OCR，默认放大 2 倍，置信度 < 0.9 的行会标出来）
python scripts/ocr_image.py <图片> --scale 2

# ② 扫描版 PDF → 每页 PNG；一页两版（2-up）的加 --split
python scripts/render_pdf.py <征信.pdf> <输出目录> --scale 2 --split

# ③ HTML 报告 → PNG（先断言没有横向溢出再截图）
node scripts/shot.cjs <报告.html> 390 <手机.png>     # 发微信用
node scripts/shot.cjs <报告.html> 1040 <存档.png>    # 存档用
```

---

## 报告长什么样

`references/示例-个人征信.html` 是标准模板（虚构数据）：

- **板块顺序固定**：关键数 → 贷款结构 → 信用卡使用率 → 新增贷款金额 → 逐笔明细（折叠）→ 查询统计 → 必须人核 → **风险与核对提示（最后）**
- **概要可下钻**：贷款 / 信用卡 / 查询记录各跟一条折叠明细，默认收起，标题写清条数
- **数据在前、清单在中、结论在后**；风险提示只用三档客观标注：`需说明` / `待核` / `正常`，每条后面写依据
- **不印阈值表**：阈值留在内部保证「每户口径一致」，依据直接写在每条提示后面
- 打印时自动展开所有折叠：`beforeprint` 事件里把 `details` 全打开
- **窄屏不溢出**：每张表包一层横向滚动容器，交付前用 `shot.cjs` 在 1040 / 390 两个宽度断言

---

## 几条不能破的口径红线

完整 12 条见 `SKILL.md`，最常踩的四条：

1. **`--` / `0` / `未读到` 是三种状态**——读不到不等于 0
2. **贷款不算使用率**——「发放额 → 余额」是本金归还进度，不是额度占用率；贷款看的是结构（担保方式 / 放款机构 × 消费性 / 经营性，两个维度各自汇总、**绝不相加**）
3. **信用卡使用率只取有授信额度的人民币账户**——外币账户、授信为 0 的账户、大额专项分期都不进分子分母（后两者计入余额合计）
4. **「担保资格审查」≥3 次只有在报告存在「相关还款责任」栏时才成立**——否则那是融资担保公司的助贷增信审查，不等于本人在为他人担保

另外：**姓名照写，证件号只留后四位，完整账号一律不写**；不印等级、不给结论。

---

## 目录结构

```
credit-report-review/
├── SKILL.md                     # 技能主文档：零标准流程、口径红线、自检清单
├── references/
│   ├── 示例-个人征信.html        # 标准报告模板（虚构数据）
│   ├── 示例-个人征信-预览.png
│   └── 示例-个人征信-手机.png
└── scripts/
    ├── ocr_image.py             # 图片本机 OCR（第一读者）
    ├── render_pdf.py            # 扫描版 PDF 渲染 + 2-up 切分
    └── shot.cjs                 # CDP 截图 + 横向溢出断言
```

> 仓库根目录就是技能目录（`SKILL.md` 在根上），所以 `git clone` 到 `~/.agents/skills/` 下即可直接使用。

---

## 隐私与数据边界

- **全程本机处理**：OCR 用本地 `rapidocr` 模型，PDF 用本地 `pdfplumber`，报告是本地生成的静态 HTML。**征信原文不上传任何服务器、不调用任何云端 API。**
- 仓库里的示例数据**全部虚构**：姓名「张示例」、企业名带「（虚构）」字样、证件号只有尾号。
- 生成的报告只含「姓名 + 证件号后四位」，不含完整证件号与账号。
- 请不要在 issue / PR 里贴真实征信原图或客户信息。

---

## 免责

本项目提供的是一套**读数与核对的方法**和报告模板，不构成信贷、法律或税务意见；所有结论须由具备资质的机构和人员自行判断。使用者应自行确保征信查询与信息使用符合授权范围和当地法规。

---

## License

MIT
