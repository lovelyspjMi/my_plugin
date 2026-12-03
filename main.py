from astrbot.api.event import filter, AstrMessageEvent, MessageChain, MessageEventResult
from astrbot.api.message_components import Plain
from astrbot.api.star import Context, Star, register
from astrbot.api import logger
from astrbot.core.utils.session_waiter import session_waiter, SessionController  # 会话控制

import random
import asyncio
import time

@register("group_chat_game", "Lori", "QQ群聊小游戏", "v1.0.0")
class MyPlugin(Star):
    def __init__(self, context: Context):
        super().__init__(context)
        self.numberbumb_value = {}

    async def initialize(self):
        """可选择实现异步的插件初始化方法，当实例化该插件类之后会自动调用该方法。"""

    # 注册指令的装饰器。指令名为 helloworld。注册成功后，发送 `/helloworld` 就会触发这个指令，并回复 `你好, {user_name}!`
    @filter.command("helloworld", priority = 10)
    async def helloworld(self, event: AstrMessageEvent):
        """这是一个 hello world 指令""" # 这是 handler 的描述，将会被解析方便用户了解插件内容。建议填写。
        user_name = event.get_sender_name()
        message_str = event.message_str # 用户发的纯文本消息字符串
        message_chain = event.get_messages() # 用户所发的消息的消息链 # from astrbot.api.message_components import *
        logger.info(message_chain)
        yield event.plain_result(f"Hello, {user_name}, 你发了 {message_str}! {message_chain}") # 发送一条纯文本消息

    # 数字炸弹游戏。接收到指令 /数字炸弹 后就会开启游戏
    @filter.command("numberbumb", alias={"数字炸弹"}, priority = 10)
    async def numberbumb_init(self, event: AstrMessageEvent):
        """数字炸弹游戏初始化"""
        thischat = event.unified_msg_origin
        # yield event.plain_result(thischat)

        self.numberbumb_value[thischat] = {"bumb" : random.randint(1,999),
                            "min_": 0, "max_": 1000, "rep_": 0}
        
        yield event.plain_result(f"数字炸弹游戏已开始!发送 (0, 1000) 之间的整数即可游玩")

    
    @filter.command("guess", alias={str(i) for i in range(1, 1001)}, priority = 0)
    async def numberbumb_game(self, event: AstrMessageEvent):
        """数字炸弹游戏具体实现"""
        thischat = event.unified_msg_origin
        st = self.numberbumb_value.get(thischat)   # 取这个会话的游戏状态, 没有就是 None
        if not st:
            return                            # 没有进行中的游戏, 静默放行，不回复

        # message_chain = MessageChain().message(f"游戏超时！已停止游戏。答案为{st["bumb"]}！")

        user_number = int(event.message_str)   # 用户发送的数字

        if st["min_"] < user_number < st["max_"]:
            st["rep_"] += 1
            if user_number > st["bumb"]:
                st["max_"] = user_number
                # 要用 yield 就必须 yield MessageEventResult，不能 yield event.send(...)
                yield event.plain_result(f"猜大了！请发送 ({st['min_']}, {st['max_']}) 之间的整数！")
            elif user_number < st["bumb"]:
                st["min_"] = user_number
                yield event.plain_result(f"猜小了！请发送 ({st['min_']}, {st['max_']}) 之间的整数！")
            else:
                yield event.plain_result(f"猜中了！一共猜了{st['rep_']}次！")
                self.numberbumb_value.pop(thischat, None)   # 结束本局，清理该会话的状态
                return
        else:
            yield event.plain_result(f"请发送 ({st['min_']}, {st['max_']}) 之间的整数！")
        return


    async def terminate(self):
        """可选择实现异步的插件销毁方法，当插件被卸载/停用时会调用。"""
