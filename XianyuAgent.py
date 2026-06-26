import re
import json
from typing import List, Dict, Optional
import os
from openai import OpenAI
from loguru import logger


class XianyuReplyBot:
    def __init__(self):
        # 初始化OpenAI客户端
        self.client = OpenAI(
            api_key=os.getenv("API_KEY"),
            base_url=os.getenv("MODEL_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1"),
        )
        self._load_product_map()
        self._init_system_prompts()
        self._init_agents()
        self.router = IntentRouter(self.agents['classify'])
        self.last_intent = None

    def _load_product_map(self):
        """加载 item_id → 话术组 映射表"""
        map_path = os.path.join("prompts", "product_map.json")
        try:
            with open(map_path, "r", encoding="utf-8") as f:
                self.product_map = json.load(f)
            logger.info(f"话术映射表已加载，共 {len(self.product_map)} 个商品ID")
        except FileNotFoundError:
            self.product_map = {}
            logger.warning("未找到 product_map.json，所有商品使用默认话术")

    def _load_group_knowledge(self, group: str) -> Optional[str]:
        """加载指定话术组的产品知识库，不存在返回 None"""
        path = os.path.join("prompts", "knowledge", f"{group}.txt")
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                return f.read()
        return None

    def _load_group_system_prompt(self, group: str) -> Optional[str]:
        """加载指定话术组的角色 prompt，不存在返回 None（使用全局默认）"""
        path = os.path.join("prompts", "system_prompt", f"{group}.txt")
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                return f.read()
        return None

    def _get_prompts_for_item(self, item_id: Optional[str]):
        """根据 item_id 返回 (product_knowledge, default_prompt)"""
        group = self.product_map.get(str(item_id)) if item_id else None

        if group:
            knowledge = self._load_group_knowledge(group)
            sys_prompt = self._load_group_system_prompt(group)
            if knowledge:
                logger.debug(f"商品 {item_id} → 话术组 [{group}]")
                return knowledge, sys_prompt or self.default_prompt
            logger.warning(f"话术组 [{group}] 无知识库文件，回退到默认")

        # 回退到全局默认
        return self._default_knowledge, self.default_prompt

    def _build_agents_for_item(self, item_id: Optional[str]):
        """为指定商品动态构建 agents（注入对应话术）"""
        knowledge, sys_prompt = self._get_prompts_for_item(item_id)

        def inject(base_prompt):
            return knowledge + "\n\n" + base_prompt if knowledge else base_prompt

        return {
            'classify': ClassifyAgent(self.client, self.classify_prompt, self._safe_filter),
            'price':    PriceAgent(self.client, inject(self.price_prompt), self._safe_filter),
            'tech':     TechAgent(self.client, inject(self.tech_prompt), self._safe_filter),
            'default':  DefaultAgent(self.client, inject(sys_prompt), self._safe_filter),
        }


    def _init_agents(self):
        """初始化各领域Agent"""
        self.agents = {
            'classify':ClassifyAgent(self.client, self.classify_prompt, self._safe_filter),
            'price': PriceAgent(self.client, self.price_prompt, self._safe_filter),
            'tech': TechAgent(self.client, self.tech_prompt, self._safe_filter),
            'default': DefaultAgent(self.client, self.default_prompt, self._safe_filter),
        }

    def _init_system_prompts(self):
        """初始化各Agent专用提示词，优先加载用户自定义文件，否则使用Example默认文件"""
        prompt_dir = "prompts"
        
        def load_prompt_content(name: str) -> str:
            """尝试加载提示词文件"""
            # 优先尝试加载 target.txt
            target_path = os.path.join(prompt_dir, f"{name}.txt")
            if os.path.exists(target_path):
                file_path = target_path
            else:
                # 尝试默认提示词 target_example.txt
                file_path = os.path.join(prompt_dir, f"{name}_example.txt")

            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()
                logger.debug(f"已加载 {name} 提示词，路径: {file_path}, 长度: {len(content)} 字符")
                return content

        try:
            # 加载分类提示词
            self.classify_prompt = load_prompt_content("classify_prompt")
            # 加载价格提示词
            self.price_prompt = load_prompt_content("price_prompt")
            # 加载技术提示词
            self.tech_prompt = load_prompt_content("tech_prompt")
            # 加载默认提示词
            self.default_prompt = load_prompt_content("default_prompt")

            # 加载全局默认产品知识库（作为无匹配时的兜底）
            pk_path = os.path.join(prompt_dir, "product_knowledge.txt")
            if os.path.exists(pk_path):
                with open(pk_path, "r", encoding="utf-8") as f:
                    self._default_knowledge = f.read()
                logger.info(f"全局默认知识库已加载，长度: {len(self._default_knowledge)} 字符")
            else:
                self._default_knowledge = ""

            logger.info("成功加载所有提示词")
        except Exception as e:
            logger.error(f"加载提示词时出错: {e}")
            raise

    def _safe_filter(self, text: str) -> str:
        """安全过滤模块：
        1. 明确的线下引流（加微信/转账等）→ 整句替换为平台提醒
        2. 敏感词（支付宝/微信）单独出现 → 删除该词，其余正常输出
        """
        import re
        # 1. 明确引流组合，整句拦截
        offplatform_patterns = [
            r"加.*微信", r"发.*微信", r"微信.*联系", r"微信.*号",
            r"加.*QQ", r"QQ.*联系",
            r"支付宝.*转账", r"转账.*支付宝", r"支付宝.*付款", r"线下.*交易", r"私下.*交易",
            r"银行卡.*转", r"转.*银行卡",
        ]
        if any(re.search(p, text) for p in offplatform_patterns):
            return "[安全提醒]请通过平台沟通"

        # 2. 敏感词省略：删除「支付宝」「微信」，保留其余内容
        sensitive_words = ["支付宝", "微信"]
        for w in sensitive_words:
            text = text.replace(w, "")
        return text

    def format_history(self, context: List[Dict]) -> str:
        """格式化对话历史，返回完整的对话记录"""
        # 过滤掉系统消息，只保留用户和助手的对话
        user_assistant_msgs = [msg for msg in context if msg['role'] in ['user', 'assistant']]
        return "\n".join([f"{msg['role']}: {msg['content']}" for msg in user_assistant_msgs])

    def generate_reply(self, user_msg: str, item_desc: str, context: List[Dict], item_id: Optional[str] = None) -> str:
        """生成回复主流程"""
        # 未配置话术的商品直接返回固定提示，不走 LLM
        if item_id and str(item_id) not in self.product_map:
            logger.info(f"商品 {item_id} 未在话术映射表中，返回默认提示")
            return "此商品未接入自动回复，待人工上线回复您。"

        formatted_context = self.format_history(context)

        # 根据 item_id 动态加载对应话术的 agents
        agents = self._build_agents_for_item(item_id)
        router = IntentRouter(agents['classify'])

        # 1. 路由决策
        detected_intent = router.detect(user_msg, item_desc, formatted_context)



        # 2. 获取对应Agent
        internal_intents = {'classify'}

        if detected_intent == 'no_reply':
            logger.info(f'意图识别完成: no_reply - 无需回复')
            self.last_intent = 'no_reply'
            return "-"
        elif detected_intent in agents and detected_intent not in internal_intents:
            agent = agents[detected_intent]
            logger.info(f'意图识别完成: {detected_intent}')
            self.last_intent = detected_intent
        else:
            agent = agents['default']
            logger.info(f'意图识别完成: default')
            self.last_intent = 'default'
        
        # 3. 获取议价次数
        bargain_count = self._extract_bargain_count(context)
        logger.info(f'议价次数: {bargain_count}')

        # 4. 生成回复
        return agent.generate(
            user_msg=user_msg,
            item_desc=item_desc,
            context=formatted_context,
            bargain_count=bargain_count
        )
    
    def _extract_bargain_count(self, context: List[Dict]) -> int:
        """
        从上下文中提取议价次数信息
        
        Args:
            context: 对话历史
            
        Returns:
            int: 议价次数，如果没有找到则返回0
        """
        # 查找系统消息中的议价次数信息
        for msg in context:
            if msg['role'] == 'system' and '议价次数' in msg['content']:
                try:
                    # 提取议价次数
                    match = re.search(r'议价次数[:：]\s*(\d+)', msg['content'])
                    if match:
                        return int(match.group(1))
                except Exception:
                    pass
        return 0

    def reload_prompts(self):
        """重新加载所有提示词"""
        logger.info("正在重新加载提示词...")
        self._init_system_prompts()
        self._init_agents()
        logger.info("提示词重新加载完成")


class IntentRouter:
    """意图路由决策器"""

    def __init__(self, classify_agent):
        self.rules = {
            'tech': {  # 技术类优先判定
                'keywords': ['参数', '规格', '型号', '连接', '对比'],
                'patterns': [
                    r'和.+比'             
                ]
            },
            'price': {
                'keywords': ['便宜', '价', '砍价', '少点'],
                'patterns': [r'\d+元', r'能少\d+']
            }
        }
        self.classify_agent = classify_agent

    def detect(self, user_msg: str, item_desc, context) -> str:
        """三级路由策略（技术优先）"""
        text_clean = re.sub(r'[^\w\u4e00-\u9fa5]', '', user_msg)
        
        # 1. 技术类关键词优先检查
        if any(kw in text_clean for kw in self.rules['tech']['keywords']):
            # logger.debug(f"技术类关键词匹配: {[kw for kw in self.rules['tech']['keywords'] if kw in text_clean]}")
            return 'tech'
            
        # 2. 技术类正则优先检查
        for pattern in self.rules['tech']['patterns']:
            if re.search(pattern, text_clean):
                # logger.debug(f"技术类正则匹配: {pattern}")
                return 'tech'

        # 3. 价格类检查
        for intent in ['price']:
            if any(kw in text_clean for kw in self.rules[intent]['keywords']):
                # logger.debug(f"价格类关键词匹配: {[kw for kw in self.rules[intent]['keywords'] if kw in text_clean]}")
                return intent
            
            for pattern in self.rules[intent]['patterns']:
                if re.search(pattern, text_clean):
                    # logger.debug(f"价格类正则匹配: {pattern}")
                    return intent
        
        # 4. 大模型兜底
        # logger.debug("使用大模型进行意图分类")
        return self.classify_agent.generate(
            user_msg=user_msg,
            item_desc=item_desc,
            context=context
        )


class BaseAgent:
    """Agent基类"""

    def __init__(self, client, system_prompt, safety_filter):
        self.client = client
        self.system_prompt = system_prompt
        self.safety_filter = safety_filter

    def generate(self, user_msg: str, item_desc: str, context: str, bargain_count: int = 0) -> str:
        """生成回复模板方法"""
        messages = self._build_messages(user_msg, item_desc, context)
        response = self._call_llm(messages)
        return self.safety_filter(response)

    def _build_messages(self, user_msg: str, item_desc: str, context: str) -> List[Dict]:
        """构建消息链"""
        return [
            {"role": "system", "content": f"【商品信息】{item_desc}\n【你与客户对话历史】{context}\n{self.system_prompt}"},
            {"role": "user", "content": user_msg}
        ]

    def _call_llm(self, messages: List[Dict], temperature: float = 0.4) -> str:
        """调用大模型"""
        response = self.client.chat.completions.create(
            model=os.getenv("MODEL_NAME", "qwen-max"),
            messages=messages,
            temperature=temperature,
            max_tokens=500,
            top_p=0.8
        )
        return response.choices[0].message.content


class PriceAgent(BaseAgent):
    """议价处理Agent"""

    def generate(self, user_msg: str, item_desc: str, context: str, bargain_count: int=0) -> str:
        """重写生成逻辑"""
        dynamic_temp = self._calc_temperature(bargain_count)
        messages = self._build_messages(user_msg, item_desc, context)
        messages[0]['content'] += f"\n▲当前议价轮次：{bargain_count}"

        response = self.client.chat.completions.create(
            model=os.getenv("MODEL_NAME", "qwen-max"),
            messages=messages,
            temperature=dynamic_temp,
            max_tokens=500,
            top_p=0.8
        )
        return self.safety_filter(response.choices[0].message.content)

    def _calc_temperature(self, bargain_count: int) -> float:
        """动态温度策略"""
        return min(0.3 + bargain_count * 0.15, 0.9)


class TechAgent(BaseAgent):
    """技术咨询Agent"""
    def generate(self, user_msg: str, item_desc: str, context: str, bargain_count: int=0) -> str:
        """重写生成逻辑"""
        messages = self._build_messages(user_msg, item_desc, context)
        # messages[0]['content'] += "\n▲知识库：\n" + self._fetch_tech_specs()

        response = self.client.chat.completions.create(
            model=os.getenv("MODEL_NAME", "qwen-max"),
            messages=messages,
            temperature=0.4,
            max_tokens=500,
            top_p=0.8,
            extra_body={
                "enable_search": True,
            }
        )

        return self.safety_filter(response.choices[0].message.content)


    # def _fetch_tech_specs(self) -> str:
    #     """模拟获取技术参数（可连接数据库）"""
    #     return "功率：200W@8Ω\n接口：XLR+RCA\n频响：20Hz-20kHz"


class ClassifyAgent(BaseAgent):
    """意图识别Agent"""

    def generate(self, **args) -> str:
        response = super().generate(**args)
        return response


class DefaultAgent(BaseAgent):
    """默认处理Agent"""

    def _call_llm(self, messages: List[Dict], *args) -> str:
        """限制默认回复长度"""
        response = super()._call_llm(messages, temperature=0.7)
        return response