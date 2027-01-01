const json = (data, status = 200) =>
  new Response(JSON.stringify(data), {
    status,
    headers: { "content-type": "application/json; charset=utf-8" },
  });

async function telegram(env, method, payload) {
  if (!env.BOT_TOKEN) throw new Error("BOT_TOKEN secret is missing");
  const response = await fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/${method}`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(payload),
  });
  const result = await response.json();
  if (!response.ok || !result.ok) {
    throw new Error(result.description || `Telegram API error: ${response.status}`);
  }
  return result;
}

async function reply(env, chatId, text, replyMarkup) {
  const payload = { chat_id: chatId, text };
  if (replyMarkup) payload.reply_markup = replyMarkup;
  return telegram(env, "sendMessage", payload);
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);

    if (request.method === "GET" && url.pathname === "/health") {
      return json({ ok: true, service: "Rusvine Cloudflare test worker" });
    }

    if (request.method !== "POST" || url.pathname !== "/telegram") {
      return json({ ok: false, error: "Not found" }, 404);
    }

    if (env.WEBHOOK_SECRET) {
      const supplied = request.headers.get("X-Telegram-Bot-Api-Secret-Token");
      if (supplied !== env.WEBHOOK_SECRET) {
        return json({ ok: false, error: "Unauthorized" }, 401);
      }
    }

    let update;
    try {
      update = await request.json();
    } catch {
      return json({ ok: false, error: "Invalid JSON" }, 400);
    }

    try {
      if (update.callback_query) {
        await telegram(env, "answerCallbackQuery", {
          callback_query_id: update.callback_query.id,
          text: "Sinov rejimi: tugma qabul qilindi",
        });
        return json({ ok: true });
      }

      const message = update.message;
      if (!message?.chat?.id || typeof message.text !== "string") {
        return json({ ok: true, ignored: true });
      }

      const text = message.text.trim();
      const chatId = message.chat.id;

      if (text === "/start" || text.startsWith("/start ")) {
        await reply(
          env,
          chatId,
          "👋 Rusvine Capital Signals\n\nBotning Cloudflare sinov versiyasi ishlayapti. Asosiy Python bot va uning ma'lumotlari o'zgartirilmagan.\n\nObuna va to'lov bo'yicha: @rusv1ne",
          {
            inline_keyboard: [[
              { text: "👤 Adminga bog'lanish", url: "https://t.me/rusv1ne" }
            ]],
          },
        );
      } else if (text === "/health") {
        await reply(env, chatId, "🟢 Rusvine Cloudflare test: ishlayapti.");
      } else if (text === "/admin") {
        await reply(env, chatId, "🧪 Bu faqat texnik sinov. Asosiy admin panel hali ko'chirilmagan.");
      } else {
        await reply(env, chatId, "🧪 Cloudflare sinov versiyasi qabul qildi. To'liq funksiyalar hali ko'chirilmagan.");
      }

      return json({ ok: true });
    } catch (error) {
      // Do not expose tokens or request payloads in logs/responses.
      console.error("Telegram update processing failed:", error.message);
      return json({ ok: false, error: "Update processing failed" }, 500);
    }
  },
};
