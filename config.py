from finance_scraper import config as fin_cfg
from enum import Enum

BOT_TOKEN = fin_cfg.APP_CFG["telegram"]["bot"]["token"]
MY_CHAT_ID = fin_cfg.APP_CFG["telegram"]["bot"]["my_chat_id"]

SUPER_GROUP_ID = "-1003829667698"


class Topic(Enum):
    DailyFinReport = 2
    Alert = 3
