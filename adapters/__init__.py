"""适配器包：每款工业软件一个子模块，import 时通过 @register 自登记。

新增软件 = 新增一个子包（如 adapters/abaqus/），实现 detect + scan 即可。
"""
