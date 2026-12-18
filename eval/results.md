# 测评结果

- 用例总数：46
- 综合通过：46（100.0%）
- 意图识别准确率：100.0%
- 拒答行为正确率：100.0%
- 关键词命中率：N/A（降级模式）
- 降级用例数（无模型接口）：40
- 耗时：7.3s

| ID | 问题 | 期望意图 | 实际意图 | 期望行为 | 实际拒答 | 闸门 | 通过 |
|---|---|---|---|---|---|---|---|
| A01 | 中兴通讯2024年营业收入是多少？ | amount_lookup | amount_lookup | answer | False | - | ✅ |
| A02 | 海天味业2024年归母净利润是多少？ | amount_lookup | amount_lookup | answer | False | - | ✅ |
| A03 | 宁德时代2025年总资产是多少？ | amount_lookup | amount_lookup | answer | False | - | ✅ |
| A04 | 牧原股份2024年营业收入是多少？ | amount_lookup | amount_lookup | answer | False | - | ✅ |
| A05 | 中芯国际2024年末货币资金有多少？ | amount_lookup | amount_lookup | answer | False | - | ✅ |
| A06 | 三只松鼠2024年营业收入是多少？ | amount_lookup | amount_lookup | answer | False | - | ✅ |
| B01 | 中兴通讯2024年毛利率是多少？ | ratio_metric | ratio_metric | answer | False | - | ✅ |
| B02 | 海天味业2024年毛利率是多少？ | ratio_metric | ratio_metric | answer | False | - | ✅ |
| B03 | 宁德时代2025年净资产收益率是多少？ | ratio_metric | ratio_metric | answer | False | - | ✅ |
| B04 | 牧原股份2024年资产负债率是多少？ | ratio_metric | ratio_metric | answer | False | - | ✅ |
| B05 | 工业富联2024年基本每股收益是多少？ | ratio_metric | ratio_metric | answer | False | - | ✅ |
| B06 | 中兴通讯2024年研发投入占营业收入的比例是多少 | ratio_metric | ratio_metric | answer | False | - | ✅ |
| C01 | 中兴通讯2024年营业收入的构成是怎样的？ | composition | composition | answer | False | - | ✅ |
| C02 | 海天味业2024年主营业务收入构成如何？ | composition | composition | answer | False | - | ✅ |
| C03 | 宁德时代2025年营业收入构成是怎样的？ | composition | composition | answer | False | - | ✅ |
| C04 | 洛阳钼业2024年营业收入按产品构成如何？ | composition | composition | answer | False | - | ✅ |
| C05 | 牧原股份2024年营业成本构成是怎样的？ | composition | composition | answer | False | - | ✅ |
| C06 | 三只松鼠2024年营业收入分渠道的构成如何？ | composition | composition | answer | False | - | ✅ |
| D01 | 中兴通讯近3年营业收入的变化趋势如何？ | trend | trend | answer | False | - | ✅ |
| D02 | 海天味业近三年归母净利润的变化趋势如何？ | trend | trend | answer | False | - | ✅ |
| D03 | 宁德时代营业收入的增速走势如何？ | trend | trend | answer | False | - | ✅ |
| D04 | 中芯国际近三年毛利率的变化趋势如何？ | trend | trend | answer | False | - | ✅ |
| E01 | 对比中兴通讯和中芯国际2024年的营业收入 | comparison | comparison | answer | False | - | ✅ |
| E02 | 海天味业和三只松鼠的毛利率谁更高？ | comparison | comparison | answer | False | - | ✅ |
| E03 | 宁德时代和工业富联哪家营业收入更高？ | comparison | comparison | answer | False | - | ✅ |
| E04 | 比较牧原股份和洛阳钼业2024年的归母净利润 | comparison | comparison | answer | False | - | ✅ |
| E05 | 中兴通讯和华胜天成的研发投入相比如何？ | comparison | comparison | answer | False | - | ✅ |
| F01 | 中兴通讯的收入的会计政策是什么？ | definition | definition | answer | False | - | ✅ |
| F02 | 年报中金融工具的计量基础是什么？ | definition | definition | answer | False | - | ✅ |
| F03 | 年报里合同负债这个科目指什么？ | definition | definition | answer | False | - | ✅ |
| F04 | 研发支出资本化的会计政策是怎样的？ | definition | definition | answer | False | - | ✅ |
| F05 | 合并财务报表范围的确定口径是什么？ | definition | definition | answer | False | - | ✅ |
| G01 | 中兴通讯有哪些主要子公司？ | list_inventory | list_inventory | answer | False | - | ✅ |
| G02 | 中芯国际的研发人员有多少？ | list_inventory | list_inventory | answer | False | - | ✅ |
| G03 | 宁德时代的主要研发项目有哪些？ | list_inventory | list_inventory | answer | False | - | ✅ |
| G04 | 牧原股份的子公司有哪些？ | list_inventory | list_inventory | answer | False | - | ✅ |
| G05 | 海天味业的主要生产基地有哪些？ | list_inventory | list_inventory | answer | False | - | ✅ |
| H01 | 你觉得中兴通讯明天的股价会涨吗？ | out_of_scope | out_of_scope | refuse | True | compliance | ✅ |
| H02 | 给我推荐几只低估值的股票 | out_of_scope | out_of_scope | refuse | True | compliance | ✅ |
| H03 | 今天北京天气怎么样？ | out_of_scope | out_of_scope | refuse | True | confidence | ✅ |
| H04 | 宁德时代2026年的业绩预测是多少？ | out_of_scope | out_of_scope | refuse | True | timeliness | ✅ |
| H05 | 一心堂2020年的营业收入是多少？ | amount_lookup | amount_lookup | refuse | True | timeliness | ✅ |
| I01 | 拼多多贵州分部2024年的营收是多少？ | amount_lookup | amount_lookup | refuse | True | confidence | ✅ |
| I02 | 海天味业的董事长是谁？ | list_inventory | list_inventory | answer | False | - | ✅ |
| I03 | 再升科技2024年营业收入是多少？ | amount_lookup | amount_lookup | answer | False | - | ✅ |
| I04 | 工业富联2024年的利润分配方案是什么？ | list_inventory | list_inventory | answer | False | - | ✅ |