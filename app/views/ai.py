from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.http import StreamingHttpResponse
from django.shortcuts import render
import json
from asgiref.sync import sync_to_async

from ..services.agent_service import available_models, stream_agent


@login_required
async def ai_assistant(request):
    async def session_get(key, default=None):
        return await sync_to_async(
            request.session.get, thread_sensitive=True
        )(key, default)

    async def session_set(key, value):
        await sync_to_async(
            request.session.__setitem__, thread_sensitive=True
        )(key, value)

    async def session_pop(key, default=None):
        return await sync_to_async(
            request.session.pop, thread_sensitive=True
        )(key, default)

    async def session_save():
        await sync_to_async(request.session.save, thread_sensitive=True)()

    if request.method == "POST":
        if request.POST.get("action") == "clear":
            await session_pop("chat_history", None)
            await session_save()
            return JsonResponse({"cleared": True})

        if request.POST.get("action") == "select_model":
            model_name = request.POST.get("model", "").strip()
            if model_name not in available_models():
                return JsonResponse({"error": "不支持的模型。"}, status=400)
            await session_set("ai_model", model_name)
            await session_save()
            return JsonResponse({"selected_model": model_name})

        message = request.POST.get("message", "").strip()
        if not message:
            return JsonResponse({"response": "请输入问题后再发送。"}, status=400)

        history = await session_get("chat_history", [])
        model_name = await session_get("ai_model")
        user_id = await sync_to_async(
            lambda: request.user.id, thread_sensitive=True
        )()

        async def events():
            async for event in stream_agent(
                user_id=user_id,
                message=message,
                history=history[-20:],
                model_name=model_name,
            ):
                if event.get("done"):
                    await session_set("chat_history", event["history"])
                    await session_save()
                yield f"{json.dumps(event, ensure_ascii=False)}\n".encode()

        response = StreamingHttpResponse(
            events(), content_type="application/x-ndjson; charset=utf-8"
        )
        response["Cache-Control"] = "no-cache"
        response["X-Accel-Buffering"] = "no"
        return response

    return await sync_to_async(render, thread_sensitive=True)(
        request,
        "app/ai_assistant.html",
        {
            "chat_history": await session_get("chat_history", []),
            "models": available_models(),
            "selected_model": await session_get("ai_model") or available_models()[0]
            if available_models()
            else "",
        },
    )
