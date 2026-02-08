import os
from loguru import logger
from dotenv import load_dotenv

from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineTask, PipelineParams

from pipecat.transports.network.fastapi_websocket import (
    FastAPIWebsocketTransport,
    FastAPIWebsocketParams,
)

from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.serializers.protobuf import ProtobufFrameSerializer

from pipecat.processors.transcript_processor import TranscriptProcessor
from pipecat.processors.aggregators.openai_llm_context import OpenAILLMContext

from pipecat.services.whisper.stt import WhisperSTTService, Model
from pipecat.services.openai.llm import OpenAILLMService
from pipecat.services.elevenlabs.tts import ElevenLabsTTSService

from pipecat.processors.frameworks.rtvi import (
    RTVIProcessor,
    RTVIConfig,
    RTVIObserver,
)

load_dotenv()


async def run_bot(websocket, conversation_id: str, agent_id: str):
    logger.info(f"[BOT] start conversation={conversation_id} agent={agent_id}")

    # ---------------- Transport ----------------
    transport = FastAPIWebsocketTransport(
        websocket=websocket,
        params=FastAPIWebsocketParams(
            audio_in_enabled=True,
            audio_out_enabled=True,
            vad_analyzer=SileroVADAnalyzer(),
            serializer=ProtobufFrameSerializer(),
        ),
    )

    # ---------------- STT / LLM / TTS ----------------
    stt = WhisperSTTService(
        model=Model.BASE,
        language="ur",
    )

    llm = OpenAILLMService(
        model="gpt-4o-mini",
        temperature=0.4,
    )

    tts = ElevenLabsTTSService(
    api_key=os.getenv("ELEVENLABS_API_KEY"),
    voice_id="21m00Tcm4TlvDq8ikWAM", 
    model_id="eleven_multilingual_v2",
)


    # ---------------- Context ----------------
    context = OpenAILLMContext(
    messages=[
        {
            "role": "system",
            "content": (
                "آپ ایک اردو وائس اسسٹنٹ ہیں۔\n"
                "ہمیشہ خالص اردو میں جواب دیں۔\n"
                "کبھی بھی ہندی، دیوناگری رسم الخط، یا ہندی الفاظ استعمال نہ کریں۔\n"
                "صرف اردو (عربی رسم الخط) استعمال کریں۔\n"
                "اگر کسی لفظ کے لیے اردو متبادل موجود ہو تو ہندی یا سنسکرت لفظ استعمال نہ کریں۔\n"
                "آواز قدرتی، شائستہ اور مکالماتی ہونی چاہیے۔\n"
                "جواب مختصر، واضح اور دوستانہ رکھیں۔"
                "اردو کے عام اور فطری الفاظ استعمال کریں جیسے:\n"
                "کیا، کیوں، کیسے، آپ، ہم، براہِ کرم، شکریہ، مدد\n"
                "اور ان ہندی الفاظ سے پرہیز کریں:\n"
                "है، नहीं، किया, क्यों, धन्यवाद"

            ),
        }
    ]
)



    context_aggregator = llm.create_context_aggregator(context)

    transcript = TranscriptProcessor()

    # ---------------- RTVI ----------------
    rtvi = RTVIProcessor(
        config=RTVIConfig(config=[])
    )

    # ---------------- Pipeline ----------------
    pipeline = Pipeline(
        [
            transport.input(),
            stt,
            transcript.user(),
            context_aggregator.user(),

            rtvi,               

            llm,
            tts,
            transport.output(),
            transcript.assistant(),
            context_aggregator.assistant(),
        ]
    )

    task = PipelineTask(
        pipeline,
        params=PipelineParams(enable_metrics=False),
        observers=[
            RTVIObserver(rtvi), 
        ],
    )

    runner = PipelineRunner(handle_sigint=False)

    try:
        await runner.run(task)
    except Exception as e:
        logger.error(f"[BOT] error: {e}", exc_info=True)
    finally:
        logger.info(f"[BOT] end conversation={conversation_id}")
