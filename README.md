# StepReview

[![CI](https://github.com/Eeeeye/zw3d-cad-automation/actions/workflows/ci.yml/badge.svg)](https://github.com/Eeeeye/zw3d-cad-automation/actions/workflows/ci.yml)

**把一个 STEP 实体变成可审阅的三视图和可复算的几何报告。** 适用于来图初检、模型变更对比和 CI 中的几何回归。命令行运行，无需 ZW3D、图形桌面或在线服务。

![由仓库内带孔支架 STEP 实际生成的顶、前、右视图](examples/expected/drawing.svg)

[输入 STEP](examples/bracket.step) · [生成脚本](examples/make_bracket.py) · [实际 JSON 报告](examples/expected/report.json) · [工程设计与运维](docs/operations.md)

## 三步试跑

在 **64 位 Windows 或 Linux x86-64** 上使用 CPython 3.11 或 3.12。在本仓库根目录运行：

```sh
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# Linux: source .venv/bin/activate
python -m pip install .
stepreview examples/bracket.step -o bracket-review.zip
```

解压 ZIP 即可在浏览器打开 `drawing.svg`；下游程序读取 `report.json`。示例是一个 80 × 50 × 36 mm 的 L 形支架，含三个通孔。内核实测体积 **47,431.859 mm³**、表面积 **15,240.478 mm²**；回归测试用独立解析公式校验这两个值。生成物不包含输入文件、绝对路径或用户名。

## 工程取舍

| 问题 | 实现与可验证证据 |
| --- | --- |
| 模型单位不同、零件不在原点 | STEP 声明单位转换为 mm；测试同时导入偏移的毫米和英寸模型，检查包围盒和投影位置。 |
| 只画包围盒会漏掉孔和曲面 | [Open CASCADE](https://github.com/Open-Cascade-SAS/OCCT) 隐线消除计算可见棱线和轮廓，然后采样成 SVG；三视图共用比例与基准。 |
| 怎么确认报告是哪一份输入的 | 对同一份输入快照做 SHA-256 并出图，记录工具和内核绑定版本，输出遵循[版本化 JSON Schema](src/stepreview/report-v1.schema.json)。 |
| 原生库失败、重复提交怎么办 | 独立工作进程、超时、同盘原子发布。默认不覆盖，显式 `--force` 也只在新结果完整后替换旧包。 |
| 仓库能跑，安装包未必能跑 | [CI](.github/workflows/ci.yml) 在 Windows/Linux、Python 3.11/3.12 构建 sdist 和 wheel，从 wheel 执行真实 CAD 测试并上传样例包。 |

## 开发验证

```sh
python -m pip install --only-binary=:all: --require-hashes -r ci.lock
python -m pip install --no-deps -e .
python -m ruff check .
python -m ruff format --check .
python -m pytest -q
python -m build
```

## 适用边界

仅处理**单一有效实体**。装配体、多实体、开放曲面和线框不在支持范围内。输出是第三角法审阅图，不含尺寸公差、PMI 或工艺标注，不能作为生产放行图纸。尚未用真实生产来料库验证容量和识别率。

仓库地址保留以兼容旧链接。原 ZW3D 插件、脚本和说明均可在 [zw3d-final](https://github.com/Eeeeye/zw3d-cad-automation/tree/zw3d-final) 查阅，不再随主线安装或维护。本项目代码遵循 [MIT](LICENSE)；第三方内核及绑定遵循各自许可。
