from astrbot.api.event import filter, AstrMessageEvent, MessageChain, MessageEventResult
from astrbot.api.message_components import Plain
from astrbot.api.star import Context, Star, register
from astrbot.api import logger
from astrbot.core.utils.session_waiter import session_waiter, SessionController  # 会话控制
import random

@register("group_chat_game", "Lori", "QQ群聊小游戏", "v1.0.0")
class MyPlugin(Star):
    def __init__(self, context: Context):
        super().__init__(context)

    async def initialize(self):
        """可选择实现异步的插件初始化方法，当实例化该插件类之后会自动调用该方法。"""

    # 注册指令的装饰器。指令名为 helloworld。注册成功后，发送 `/helloworld` 就会触发这个指令，并回复 `你好, {user_name}!`
    @filter.command("helloworld")
    async def helloworld(self, event: AstrMessageEvent):
        """这是一个 hello world 指令""" # 这是 handler 的描述，将会被解析方便用户了解插件内容。建议填写。
        user_name = event.get_sender_name()
        message_str = event.message_str # 用户发的纯文本消息字符串
        message_chain = event.get_messages() # 用户所发的消息的消息链 # from astrbot.api.message_components import *
        logger.info(message_chain)
        yield event.plain_result(f"Hello, {user_name}, 你发了 {message_str}! {message_chain}") # 发送一条纯文本消息

    # 数字炸弹游戏。接收到指令 /数字炸弹 后就会开启游戏
    @filter.command("numberbumb", alias={"数字炸弹"})
    async def numberbumb(self, event: AstrMessageEvent):
        """数字炸弹游戏具体实现"""

        bumb = random.randint(1, 999)
        min_, max_, rep_ =0, 1000, 0
        try:
            yield event.plain_result(f"数字炸弹游戏已开始!发送 (0, 1000) 之间的整数即可游玩")

            @session_waiter(
                timeout=120, record_history_chains=False
            )  # 注册会话控制器，超时 120 秒，不记录历史消息链

            async def empty_mention_waiter(
                controller: SessionController, event: AstrMessageEvent
            ):
                nonlocal min_, max_, rep_, bumb
                try:
                    user_number = int(event.message_str) # 用户发送的数字
                except ValueError:
                    # 接收到非整数消息，静默忽略
                    return
                rep_ += 1

                if min_ < user_number < max_:
                    if user_number > bumb:
                        # 开区间语义：猜大了就以它为新上界（不含），下界不变
                        max_ = user_number
                        # 发送回复，不能使用 yield
                        await event.send(event.plain_result(f"猜大了！请发送 ({min_}, {max_}) 之间的整数！"))
                    elif user_number < bumb:
                        min_ = user_number
                        await event.send(event.plain_result(f"猜小了！请发送 ({min_}, {max_}) 之间的整数！"))
                    else:
                        await event.send(event.plain_result(f"猜中了！一共猜了{rep_}次！"))
                        controller.stop()
                        return
                else:
                    await event.send(event.plain_result(f"请发送 ({min_}, {max_}) 之间的整数！"))
                    return

                # 只有落在区间内的整数猜测才重置超时
                controller.keep(timeout=120, reset_timeout=True)
                return
                # 退出当前方法，不执行后续逻辑，但此会话并未中断，后续的用户输入仍然会进入当前会话

                # controller.stop() # 停止会话控制器，会立即结束。
                # 如果记录了历史消息链，可以通过 controller.get_history_chains() 获取历史消息链

            try:
                await empty_mention_waiter(event)
            except TimeoutError as _:  # 当超时后，会话控制器会抛出 TimeoutError
                yield event.plain_result(f"超出时间限制，游戏结束！炸弹是{bumb}！")
            except Exception as error_inf:
                yield event.plain_result("发生错误，请联系管理员: " + str(error_inf))
            finally:
                event.stop_event()
        except Exception as error_inf:
            logger.error("handle_empty_mention error: " + str(error_inf))

            


    async def terminate(self):
        """可选择实现异步的插件销毁方法，当插件被卸载/停用时会调用。"""
