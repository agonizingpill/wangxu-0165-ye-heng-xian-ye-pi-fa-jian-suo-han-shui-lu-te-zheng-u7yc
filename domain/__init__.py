"""叶衡 · 鲜叶批发检索含水率特征。按命令和资源名称注册业务入口。"""
from domain import list_lot_handler
from domain import sample_handler
from domain import estimate_handler
from domain import compare_handler
from domain import bid_handler

ACTIONS = {
    'list_lot': list_lot_handler,
    'sample': sample_handler,
    'estimate': estimate_handler,
    'compare': compare_handler,
    'bid': bid_handler,
}
TABLES = {module.TABLE: module.Model for module in ACTIONS.values()}
NAME = '叶衡 · 鲜叶批发检索含水率特征'
