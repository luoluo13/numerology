async function request(path, options = {}) {
  const opts = {
    headers: { "Content-Type": "application/json" },
    ...options,
  };
  if (opts.body && typeof opts.body !== "string") {
    opts.body = JSON.stringify(opts.body);
  }
  let resp;
  try {
    resp = await fetch(path, opts);
  } catch (e) {
    throw new Error("无法连接本地服务，请确认后端已启动");
  }
  let data = null;
  const text = await resp.text();
  try {
    data = text ? JSON.parse(text) : {};
  } catch (e) {
    data = { detail: text };
  }
  if (!resp.ok) {
    const detail = data && data.detail;
    let msg = "请求失败";
    if (typeof detail === "string") msg = detail;
    else if (Array.isArray(detail)) msg = detail.map((d) => d.msg || "").join("，");
    throw new Error(msg || `请求失败 ${resp.status}`);
  }
  return data;
}

async function sse(path, body, handlers = {}) {
  const { onDelta, onDone, onError } = handlers;
  let resp;
  try {
    resp = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
      body: JSON.stringify(body || {}),
    });
  } catch (e) {
    const err = new Error("无法连接本地服务，请确认后端已启动");
    if (onError) onError(err.message);
    return;
  }
  if (!resp.ok) {
    let msg = "请求失败";
    try {
      const data = await resp.json();
      if (typeof data.detail === "string") msg = data.detail;
    } catch (e) { /* ignore */ }
    if (onError) onError(msg);
    return;
  }
  const reader = resp.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";
  let finished = false;
  const handleBlock = (block) => {
    const lines = block.split("\n");
    for (const line of lines) {
      if (!line.startsWith("data:")) continue;
      const raw = line.slice(5).trim();
      if (!raw) continue;
      let obj;
      try { obj = JSON.parse(raw); } catch (e) { continue; }
      if (obj.type === "delta") {
        if (onDelta) onDelta(obj.content || "");
      } else if (obj.type === "done") {
        finished = true;
        if (onDone) onDone(obj);
      } else if (obj.type === "error") {
        finished = true;
        if (onError) onError(obj.message || "生成失败");
      }
    }
  };
  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let idx;
      while ((idx = buffer.indexOf("\n\n")) >= 0) {
        const block = buffer.slice(0, idx);
        buffer = buffer.slice(idx + 2);
        handleBlock(block);
      }
    }
    if (buffer.trim()) handleBlock(buffer);
    if (!finished && onError) onError("连接中断，请稍后重试");
  } catch (e) {
    if (!finished && onError) onError("连接中断，请稍后重试");
  }
}

export const api = {
  meta: () => request("/api/meta"),
  profiles: {
    list: () => request("/api/profiles"),
    create: (data) => request("/api/profiles", { method: "POST", body: data }),
    update: (id, data) => request(`/api/profiles/${id}`, { method: "PUT", body: data }),
    remove: (id) => request(`/api/profiles/${id}`, { method: "DELETE" }),
  },
  readings: {
    calculate: (data) => request("/api/readings/calculate", { method: "POST", body: data }),
    list: (params = {}) => {
      const q = new URLSearchParams();
      if (params.technique) q.set("technique", params.technique);
      if (params.q) q.set("q", params.q);
      const qs = q.toString();
      return request("/api/readings" + (qs ? `?${qs}` : ""));
    },
    get: (id) => request(`/api/readings/${id}`),
    remove: (id) => request(`/api/readings/${id}`, { method: "DELETE" }),
    ai: (id, handlers) => sse(`/api/readings/${id}/ai`, {}, handlers),
  },
  chats: {
    list: () => request("/api/chats"),
    create: (data) => request("/api/chats", { method: "POST", body: data }),
    get: (id) => request(`/api/chats/${id}`),
    update: (id, data) => request(`/api/chats/${id}`, { method: "PATCH", body: data }),
    remove: (id) => request(`/api/chats/${id}`, { method: "DELETE" }),
    send: (id, content, handlers) => sse(`/api/chats/${id}/messages`, { content }, handlers),
  },
  settings: {
    get: () => request("/api/settings"),
    save: (data) => request("/api/settings", { method: "PUT", body: data }),
    test: (data) => request("/api/settings/test", { method: "POST", body: data }),
  },
  library: {
    books: () => request("/api/library/books"),
    context: (book, line) => request(`/api/library/context?${new URLSearchParams({ book, line })}`),
    search: (q, book) => {
      const params = new URLSearchParams({ q });
      if (book && book !== "全部") params.set("book", book);
      return request(`/api/library/search?${params.toString()}`);
    },
  },
};
