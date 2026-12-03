from astrbot.api.event import filter, AstrMessageEvent, MessageChain, MessageEventResult
from astrbot.api.message_components import At, Plain
from astrbot.api.star import Context, Star, register
from astrbot.api import logger
from astrbot.core.utils.session_waiter import session_waiter, SessionController  # 会话控制
from astrbot.api import AstrBotConfig

import random
import asyncio
import time


@register("group_chat_game", "Lori", "QQ群聊小游戏", "v1.0.0")
class MyPlugin(Star):
    def __init__(self, context: Context, config: AstrBotConfig):
        super().__init__(context)
        self._game_value = {}
        self.config = config
        self._task_cleaner = None # 清理后台任务的句柄

    async def initialize(self):
        """可选择实现异步的插件初始化方法，当实例化该插件类之后会自动调用该方法。"""
        self._task_cleaner = asyncio.create_task(self._timeout_cleaner())

    async def _timeout_cleaner(self):
        """后台持续扫描超时任务并清除"""
        while True:
            try:
                await asyncio.sleep(30)
                now = time.time()
                for chatid in list(self._game_value.keys()):
                    st = self._game_value.get(chatid)
                    if not st or now <= st["expire"]:
                        continue
                    if st["game"] == "数字炸弹":
                        await self.context.send_message(chatid, MessageChain([Plain(f"{st["game"]}超时结束！炸弹是{st['bumb']}！")]))
                    else:
                        await self.context.send_message(chatid, MessageChain([Plain(f"结束了一个进行中的任务")]))
                    self._game_value.pop(chatid, None)
            except asyncio.CancelledError:
                break
            except Exception as error_info:
                logger.error(f"超时清理出错: {error_info}")

    # 注册指令的装饰器。指令名为 helloworld。注册成功后，发送 `/helloworld` 就会触发这个指令，并回复 `你好, {user_name}!`
    @filter.command("helloworld", priority = 10)
    async def helloworld(self, event: AstrMessageEvent):
        """这是一个 hello world 指令""" # 这是 handler 的描述，将会被解析方便用户了解插件内容。建议填写。
        user_name = event.get_sender_name()
        user_id = event.get_sender_id() # 字符串，"123456789"
        self_id = event.get_self_id() # 字符串，"123456789"
        message_str = event.message_str # 用户发的纯文本消息字符串
        message_chain = event.get_messages() # 用户所发的消息的消息链 # from astrbot.api.message_components import *
        logger.info(message_chain)
        yield event.plain_result(f"Hello, {user_name}, 你发了 {message_str}!\n user_id: {user_id}\n message_chain: {message_chain}\n self_id: {self_id}") # 发送一条纯文本消息

#------------------------------------------------禁言函数----------------------------------------------
    @filter.command("mute_")
    async def mute(self, event: AstrMessageEvent,id: int, seconds: int):
        try:
            await event.bot.call_action(
                "set_group_ban",
                group_id=int(event.get_group_id()),  
                user_id=id, 
                duration=seconds
                )
        except Exception as error_info:
            logger.error(f"禁言失败: {error_info}")

#---------------------------------------------获取被@者qq号----------------------------------------------

    def get_at_id(self, event: AstrMessageEvent):
        """返回被 @ 的 QQ 列表（去掉 @全体 和 @机器人自己）"""
        me = event.get_self_id()
        out = []
        for i in event.get_messages():
            if isinstance(i, At):
                id = str(i.qq)
                if id in ("all", me):
                    continue
                out.append(id)
        return out
            
#---------------------------- 数字炸弹游戏: 接收到指令 #数字炸弹 后开启游戏 -----------------------------

    @filter.command("numberbumb", alias={"数字炸弹"}, priority = 10)
    async def numberbumb_init(self, event: AstrMessageEvent):
        """数字炸弹游戏初始化"""
        thischat_numbumb = event.unified_msg_origin # 记录numbumb在哪个会话中开启
        # yield event.plain_result(thischat_numbumb)
        st = self._game_value.get(thischat_numbumb)   # 取这个会话的数字炸弹的游戏状态, 没有就是 None
        if st:
            yield event.plain_result("当前群聊已有正在进行的游戏！请等待当前游戏结束！")
            return

        cfg = self.config["numbumb"]
        self._game_value[thischat_numbumb] = {
            "game": '数字炸弹',
            "bumb": random.randint(cfg["min_"] + 1,cfg["max_"] - 1),
            "min_": cfg["min_"],
            "max_": cfg["max_"],
            "rep_": 0,
            "expire": time.time() + cfg["timeout"]
        }
        
        yield event.plain_result(f"数字炸弹游戏已开始！发送 #({cfg['min_']}, {cfg['max_']}) 之间的整数即可游玩")


    @filter.command("guess", alias={str(i) for i in range(1, 1000)}, priority = 0)
    async def numberbumb_game(self, event: AstrMessageEvent):
        """数字炸弹游戏具体实现"""
        thischat_numbumb = event.unified_msg_origin
        st = self._game_value.get(thischat_numbumb)   # 取这个会话的数字炸弹的游戏状态, 没有就是 None
        if not st or st.get("game") != "数字炸弹":
            return                            # 没有进行中的数字炸弹游戏, 静默放行，不回复

        # message_chain = MessageChain().message(f"游戏超时！已停止游戏。答案为{st["bumb"]}！")
        try:
            user_number = int(event.message_str)   # 用户发送的数字
        except ValueError:
            return
        st["expire"] = time.time() + self.config["numbumb"]["timeout"] # 刷新结束时间
        if not (st["min_"] < user_number < st["max_"]):
            yield event.plain_result(f"请发送 #({st['min_']}, {st['max_']}) 之间的整数！")
            return
        st["rep_"] += 1
        if user_number > st["bumb"]:
            st["max_"] = user_number
            # 要用 yield 就必须 yield MessageEventResult，不能 yield event.send(...)
            yield event.plain_result(f"猜大了！请发送 #({st['min_']}, {st['max_']}) 之间的整数！")
        elif user_number < st["bumb"]:
            st["min_"] = user_number
            yield event.plain_result(f"猜小了！请发送 #({st['min_']}, {st['max_']}) 之间的整数！")
        else:
            yield event.plain_result(f"猜中了！一共猜了{st['rep_']}次！")
            self._game_value.pop(thischat_numbumb, None)   # 结束本局，清理该会话的状态
            return
        
        if st['max_'] - st['min_'] == 2:
            yield event.chain_result([
                Plain("恭喜"),
                At(qq=event.get_sender_id()),
                Plain(f"让别人猜无可猜！\n\n一共猜了{st['rep_']}次！"),
            ])
            await self.mute(event, int(event.get_sender_id()), self.config["numbumb"]['mutetime'])
            self._game_value.pop(thischat_numbumb, None)
        return
# ---------------------------------------- end numbumb ---------------------------------------------

# -------------------------------- 射击决斗游戏: 接收到指令 #决斗 后开始游戏 -----------------------------

    @filter.command("start_shot_duel", alias = {"决斗"}, priority = 10)
    async def duel_init(self, event: AstrMessageEvent):
        """射击决斗初始化"""
        thischat_duel = event.unified_msg_origin # 记录duel在哪个会话中开启
        st = self._game_value.get(thischat_duel)
        if st:
            yield event.plain_result("当前群聊有正在进行的游戏！请等待当前游戏结束！")
            return
        
        cfg = self.config["shot_duel"]
        targets = self.get_at_id(event)
        if not targets:
            yield event.plain_result("你需要 @ 一个对手才能发起决斗！")
            return
        
        p1 = event.get_sender_id()
        p2 = targets[0]
        if(p2 == p1):
            yield event.plain_result("和自己决斗吗？可惜这世上没有第二个你")
            return

        self._game_value[thischat_duel] = {
            "game": '射击决斗',
            "expire": time.time() + cfg["readytime"],
            "bullet": random.randint(1, cfg["shots"]),
            "p1": p1,
            "p2": p2,
            "ready": 0,
            "turn": 1,
            "first": None,
            "shots" : cfg["shots"]
        }
        yield event.chain_result([
            At(qq=p1),
            Plain("向"),
            At(qq=p2),
            Plain(f" 发起决斗！\n请"),
            At(qq=p2),
            Plain(f"在 {cfg["readytime"]} 秒内发送 #上膛 接受挑战！")
        ])

    @filter.command("ready_for_duel", alias = {"上膛"}, priority = 0)
    async def ready_for_duel(self, event: AstrMessageEvent):
        """射击决斗准备阶段"""
        thischat_duel = event.unified_msg_origin
        st = self._game_value.get(thischat_duel)
        if not st or st.get("game") != "射击决斗":
            return                            # 没有进行中的决斗, 放行
        user_id = event.get_sender_id()
        rd = st["ready"]
        p1 = st["p1"]
        p2 = st["p2"]
        if user_id == st["p2"]:
            if rd == 1:
                yield event.plain_result("你已经接受决斗了！")
                return
            st["ready"] += 1
            yield event.chain_result([
                At(qq=p2),
                Plain("接受了"),
                At(qq=p1),
                Plain(f"的决斗挑战！决斗正式开始！\n发送 #开枪 即可射击！")
            ])
        return

    @filter.command("duel_start", alias = {"开枪"}, priority = 0)
    async def duel_start(self, event: AstrMessageEvent):
        """射击决斗具体实现"""
        thischat_duel = event.unified_msg_origin
        st = self._game_value.get(thischat_duel)
        if not st or st.get("game") != "射击决斗":
            return                            # 没有进行中的决斗, 放行
        user_id = event.get_sender_id()
        rd = st["ready"]
        turn = st["turn"]
        p1 = st["p1"]
        p2 = st["p2"]
        bullet = st["bullet"]
        shot = st["shots"]
        mutetime = random.randint(self.config["shot_duel"]["mutetime"]["min_"], self.config["shot_duel"]["mutetime"]["max_"])
        if user_id == p1 or user_id == p2:
            st["expire"] = time.time() + self.config["shot_duel"]["timeout"] # 刷新结束时间
            if rd == 0:
                yield event.plain_result("决斗还没有被接受！")
                return
            if st["first"] is None:
                st["first"] = user_id
            fst = st["first"]
            sec = p2 if fst == p1 else p1
            if rd == 1:
                if turn == shot - 1 and bullet == shot and user_id == fst:
                    yield event.chain_result([
                        At(qq=fst),
                        Plain("扣下扳机，是空包弹\n由于只剩最后一颗子弹，"),
                        At(qq=sec),
                        Plain("被击中！\n恭喜"),
                        At(qq=fst),
                        Plain("赢下了这场决斗！"),
                    ])
                    await self.mute(event, sec, mutetime)
                    self._game_value.pop(thischat_duel, None)
                    return
                elif turn == shot - 1 and bullet == shot and user_id == sec:
                    yield event.chain_result([
                        At(qq=sec),
                        Plain("扣下扳机，是空包弹\n由于只剩最后一颗子弹，"),
                        At(qq=fst),
                        Plain("被击中！\n恭喜"),
                        At(qq=sec),
                        Plain("赢下了这场决斗！"),
                    ])
                    await self.mute(event, fst, mutetime)
                    self._game_value.pop(thischat_duel, None)
                    return


                if turn == bullet:
                    if turn % 2 == 1 and user_id == fst:
                        yield event.chain_result([
                            At(qq=fst),
                            Plain("扣下扳机，“砰！”\n恭喜"),
                            At(qq=sec),
                            Plain("赢下了这场决斗！")
                        ])
                        await self.mute(event, fst, mutetime)
                        self._game_value.pop(thischat_duel, None)
                        return
                    
                    elif turn % 2 == 0 and user_id == sec:
                        yield event.chain_result([
                            At(qq=sec),
                            Plain("扣下扳机，“砰！”\n恭喜"),
                            At(qq=fst),
                            Plain("赢下了这场决斗！")
                        ])
                        await self.mute(event, sec, mutetime)
                        self._game_value.pop(thischat_duel, None)
                        return
                    
                    else:
                        return
                else:
                    if turn % 2 == 1 and user_id == fst:
                        yield event.chain_result([
                            At(qq=fst),
                            Plain("扣下扳机，是空包弹\n决斗继续！")
                        ])
                        st["turn"] += 1
                    elif turn % 2 == 0 and user_id == sec:
                        yield event.chain_result([
                            At(qq=sec),
                            Plain("扣下扳机，是空包弹\n决斗继续！")
                        ])
                        st["turn"] += 1
        else:
            return





    async def terminate(self):
        """可选择实现异步的插件销毁方法，当插件被卸载/停用时会调用。"""
        if self._task_cleaner:
            self._task_cleaner.cancel()
            self._task_cleaner = None
