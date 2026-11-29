# Phase6 可选 AI 解读

已完成三次本地 DeepSeek 调用。压力单题的六条引用全部匹配，两轮综合回答均漏引且有解释偏差。详见[评测报告](report.md)。

输入是 [Phase5 正式批次](../phase5/report.md)的已验证归档。输出包括结构化证据、解读提示词、离线报告以及可选的模型回答和引用核对。模型用于解释观测结果。它的输出属于实验报告材料。

在仓库根目录执行下列命令。离线命令只需要 Python 标准库。在线命令使用本机监听 `127.0.0.1:11434` 的 Ollama 与已安装的模型。

```sh
python3 phase/phase6/scripts/run.py
ollama list
python3 phase/phase6/scripts/run.py --model deepseek-r1:70b
python3 phase/phase6/scripts/run.py --model deepseek-r1:70b --task timeline
python3 -m unittest discover -s tests -p test_phase6.py -v
```

使用 `--input-root`、`--output-root` 或 `--timeout` 选择归档、输出位置或请求超时。默认每次创建独立的 `runs/` 子目录。

- `summary.json` 包含 schema 版本、配置、观测范围、带单位和来源的证据，以及输入 SHA-256。只读取 Phase5 清单中已核对的评测输入。
- `prompt.txt` 可直接用于手工解读。无服务时仍可读 `offline.md`，尝试调用时如连接失败，`status.json` 会记录原因。
- `model.json`、`request.json` 和 `response.json` 记录模型、采样参数和原始返回。Ollama 本地接口无需 API 密钥。
- `answer.txt` 为模型可见回答，`evaluation.json` 核对每题及引用编号和数字。解释准确性由报告中的人工复核判断。

实验范围见[设计](design.md)，检查项见[实施清单](implementation-plan.md)。返回[阶段总览](../README.md)。
