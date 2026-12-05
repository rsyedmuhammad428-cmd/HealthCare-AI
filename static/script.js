const API = "";
const GUEST_HISTORY_TURNS = 5;
let token = localStorage.getItem("hc_token") || null;
let username = localStorage.getItem("hc_username") || "Guest";
let chatActive = false;
let attachedFile = null;
// Guests have no server-side history, so the last few turns are kept here
// and sent with each request to give the assistant conversation context.
let guestHistory = [];

const INTENT_MAP = {
    emergency: { icon: "🚨", label: "Emergency" },
    research: { icon: "🔬", label: "Research" },
    lifestyle: { icon: "🌿", label: "Lifestyle" },
    report: { icon: "📄", label: "Report" },
    general: { icon: "💬", label: "General" },
};

document.addEventListener("DOMContentLoaded", () => {
    updateUI();
    setupInput();
    if (token) loadSidebarHistory();
});

// ── UI ──────────────────────────────────────────────
function updateUI() {
    const loggedIn = !!token;
    document.getElementById("sideUsername").textContent = username;
    document.getElementById("sideAvatar").textContent = username[0].toUpperCase();
    document.getElementById("sideRole").textContent = loggedIn ? "Logged in ✓" : "Click to login";
    document.getElementById("authTopBtn").textContent = loggedIn ? "Logout" : "Login";
    document.getElementById("userCard").onclick = loggedIn ? confirmLogout : showAuthModal;
    document.getElementById("userActionBtn").onclick = loggedIn ? confirmLogout : showAuthModal;
}

function showToast(msg) {
    let t = document.getElementById("toast");
    if (!t) {
        t = document.createElement("div");
        t.id = "toast";
        t.className = "toast";
        document.body.appendChild(t);
    }
    t.textContent = msg;
    t.style.opacity = "1";
    clearTimeout(t._timer);
    t._timer = setTimeout(() => (t.style.opacity = "0"), 2500);
}

// ── Sidebar & pages ─────────────────────────────────
function openSidebar() {
    document.getElementById("sidebar").classList.add("open");
    document.getElementById("overlay").classList.add("show");
}
function closeSidebar() {
    document.getElementById("sidebar").classList.remove("open");
    document.getElementById("overlay").classList.remove("show");
}

function showWelcome() {
    document.getElementById("welcomePage").style.display = "flex";
    document.getElementById("chatPage").style.display = "none";
    chatActive = false;
}
function showChatPage() {
    document.getElementById("welcomePage").style.display = "none";
    document.getElementById("chatPage").style.display = "flex";
    chatActive = true;
}

function goToChat(mode) {
    showChatPage();
    const labels = {
        emergency: "🚨 Emergency",
        research: "🔬 Research",
        lifestyle: "🌿 Lifestyle",
        general: "💬 General",
    };
    const placeholders = {
        emergency: "Describe your emergency situation...",
        research: "Ask about diseases, treatments, AI in healthcare...",
        lifestyle: "Ask about diet, sleep, exercise, wellness routines...",
        general: "Ask any health or medical question...",
    };
    const label = document.getElementById("chatModeLabel");
    if (label) label.textContent = labels[mode] || labels.general;
    const input = document.getElementById("msgInput");
    input.placeholder = placeholders[mode] || "Ask about health...";
    input.focus();
    closeSidebar();
}

function newChat() {
    document.getElementById("messages").innerHTML = "";
    guestHistory = [];
    showWelcome();
    closeSidebar();
}

function clearChat() {
    if (!confirm("Clear current chat messages?")) return;
    document.getElementById("messages").innerHTML = "";
    guestHistory = [];
    showToast("Chat cleared 🗑");
}

async function clearAllHistory() {
    if (!token) {
        showToast("Please login to clear saved history!");
        return;
    }
    if (!confirm("Clear all saved chat history? This cannot be undone.")) return;
    try {
        const res = await fetch(`${API}/api/clear?token=${encodeURIComponent(token)}`, { method: "POST" });
        const data = await res.json();
        if (data.status === "ok") {
            document.getElementById("historyList").innerHTML = "";
            showToast("All history cleared! 🗑");
        }
    } catch {
        showToast("Failed to clear history. Try again.");
    }
}

// ── Chat ────────────────────────────────────────────
async function sendMessage() {
    const input = document.getElementById("msgInput");
    const msg = input.value.trim();
    if (!msg && !attachedFile) return;
    const fileToSend = attachedFile;
    input.value = "";
    input.style.height = "auto";
    if (!chatActive) showChatPage();

    addMessage(msg, "user", "", fileToSend ? [fileToSend] : []);
    removeAttachment();
    showTyping();

    const history = token ? [] : guestHistory.slice(-GUEST_HISTORY_TURNS);
    try {
        let res;
        if (fileToSend) {
            const formData = new FormData();
            formData.append("file", fileToSend);
            formData.append("message", msg);
            formData.append("token", token || "");
            formData.append("history", JSON.stringify(history));
            res = await fetch(`${API}/api/chat-upload`, { method: "POST", body: formData });
        } else {
            res = await fetch(`${API}/api/chat`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ message: msg, token, history }),
            });
        }
        const data = await res.json().catch(() => null);
        hideTyping();
        if (res.ok && data && data.status === "ok") {
            const userText = msg || `Analyze ${fileToSend.name}`;
            addMessage(data.response, "ai", data.intent);
            addHistoryItem(userText, data.response, data.intent);
            if (!token) {
                guestHistory.push({ message: userText, response: data.response, intent: data.intent });
                guestHistory = guestHistory.slice(-GUEST_HISTORY_TURNS);
            }
        } else {
            const detail = data?.detail || data?.response || "Sorry, something went wrong. Please try again.";
            addMessage(typeof detail === "string" ? detail : "Invalid request.", "ai", "general");
        }
    } catch (e) {
        hideTyping();
        addMessage(`Connection error. ${e?.message || "Make sure the server is running."}`, "ai", "general");
    }
}

// ── Attachments ─────────────────────────────────────
const VALID_EXTS = [".pdf", ".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".tif", ".docx", ".txt"];

function handleAttachClick() {
    document.getElementById("chatFileInput").click();
}

function getFileIcon(file) {
    const ext = file.name.split(".").pop().toLowerCase();
    if ((file.type || "").startsWith("image/")) return "🖼️";
    if (ext === "pdf") return "📄";
    if (["doc", "docx"].includes(ext)) return "📝";
    if (ext === "txt") return "📃";
    return "📎";
}

function formatFileSize(bytes) {
    if (bytes < 1024) return bytes + " B";
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + " KB";
    return (bytes / (1024 * 1024)).toFixed(1) + " MB";
}

function fileCardHtml(file, cls) {
    return `
        <div class="${cls}-icon">${getFileIcon(file)}</div>
        <div class="${cls}-info">
            <div class="${cls}-name">${escapeHtml(file.name)}</div>
            <div class="${cls}-meta">${formatFileSize(file.size)}</div>
        </div>`;
}

function renderAttachmentPreview() {
    document.getElementById("attachmentPreview")?.remove();
    if (!attachedFile) return;
    const preview = document.createElement("div");
    preview.id = "attachmentPreview";
    preview.className = "attachment-preview";
    preview.innerHTML = fileCardHtml(attachedFile, "attachment") +
        `<button class="attachment-remove" onclick="removeAttachment()" title="Remove file">✕</button>`;
    const inputArea = document.querySelector(".input-area");
    if (inputArea) inputArea.insertBefore(preview, inputArea.firstChild);
}

function removeAttachment() {
    attachedFile = null;
    document.getElementById("attachmentPreview")?.remove();
    const input = document.getElementById("chatFileInput");
    if (input) input.value = "";
}

function handleAttachSelect(e) {
    const file = e.target.files[0];
    if (!file) return;
    const ext = "." + file.name.split(".").pop().toLowerCase();
    if (!VALID_EXTS.includes(ext)) {
        showToast("Unsupported file. Use PDF, image, DOCX or TXT.");
        return;
    }
    if (file.size > 10 * 1024 * 1024) {
        showToast("File too large (max 10 MB)");
        return;
    }
    attachedFile = file;
    renderAttachmentPreview();
    showToast(`Attached: ${file.name}`);
}

// ── Message rendering ───────────────────────────────
function escapeHtml(text) {
    return String(text ?? "")
        .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
}

function formatInline(text) {
    // `text` is already HTML-escaped; only http(s) links are turned into anchors.
    return text
        .replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g,
            '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>')
        .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
        .replace(/(^|[^*])\*([^*\n]+)\*/g, "$1<em>$2</em>")
        .replace(/`([^`]+)`/g, "<code>$1</code>");
}

/** Minimal, safe Markdown renderer for assistant replies (input is escaped first). */
function formatText(raw) {
    const lines = escapeHtml(raw).split("\n");
    const html = [];
    let list = null;
    const closeList = () => { if (list) { html.push(`</${list}>`); list = null; } };

    let table = null;
    const closeTable = () => {
        if (!table) return;
        const [head, ...body] = table;
        const cells = (row, tag) => row.map(c => `<${tag}>${formatInline(c)}</${tag}>`).join("");
        html.push(`<div class="md-table"><table><thead><tr>${cells(head, "th")}</tr></thead><tbody>` +
            body.map(r => `<tr>${cells(r, "td")}</tr>`).join("") + "</tbody></table></div>");
        table = null;
    };

    for (const line of lines) {
        let m;
        if (/^\s*\|.*\|\s*$/.test(line)) {
            closeList();
            if (/^\s*\|[\s:|-]+\|\s*$/.test(line)) continue; // header separator row
            const row = line.trim().slice(1, -1).split("|").map(c => c.trim());
            (table = table || []).push(row);
            continue;
        }
        closeTable();
        if ((m = line.match(/^\s*#{1,6}\s+(.*)$/))) {
            closeList();
            html.push(`<div class="md-h">${formatInline(m[1])}</div>`);
        } else if ((m = line.match(/^\s*(?:[-*•]|\d+\.)\s+(.*)$/))) {
            const type = /^\s*\d+\./.test(line) ? "ol" : "ul";
            if (list !== type) { closeList(); html.push(`<${type}>`); list = type; }
            html.push(`<li>${formatInline(m[1])}</li>`);
        } else if (/^\s*&gt;\s?/.test(line)) {
            closeList();
            html.push(`<blockquote>${formatInline(line.replace(/^\s*&gt;\s?/, ""))}</blockquote>`);
        } else if (!line.trim()) {
            closeList();
            html.push("<br>");
        } else {
            closeList();
            html.push(`<div>${formatInline(line)}</div>`);
        }
    }
    closeList();
    closeTable();
    return html.join("");
}

function addMessage(text, role, intent = "", attachments = []) {
    const msgs = document.getElementById("messages");
    const wrap = document.createElement("div");
    wrap.className = `msg ${role}`;
    const avatar = role === "user" ? escapeHtml(username[0].toUpperCase()) : "🏥";

    const cleanIntent = (intent || "").toLowerCase().trim();
    const config = INTENT_MAP[cleanIntent];
    const badgeHtml = role === "ai" && config
        ? `<div class="msg-badge ${cleanIntent}">${config.icon} ${config.label}</div>` : "";

    let bubble = attachments
        .map(file => `<div class="msg-file-card">${fileCardHtml(file, "msg-file")}</div>`)
        .join("");
    if (text) bubble += `<div class="msg-text">${formatText(text)}</div>`;

    const time = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    wrap.innerHTML = `
        <div class="msg-avatar">${avatar}</div>
        <div class="msg-body">
            ${badgeHtml}
            <div class="msg-bubble ${config ? cleanIntent : ""}">${bubble}</div>
            <div class="msg-time">${time}</div>
        </div>`;
    msgs.appendChild(wrap);
    msgs.scrollTop = msgs.scrollHeight;
}

function showTyping() {
    const msgs = document.getElementById("messages");
    const d = document.createElement("div");
    d.className = "msg ai";
    d.id = "typingIndicator";
    d.innerHTML = `
        <div class="msg-avatar">🏥</div>
        <div class="msg-body">
            <div class="typing-bubble"><span></span><span></span><span></span></div>
        </div>`;
    msgs.appendChild(d);
    msgs.scrollTop = msgs.scrollHeight;
}
function hideTyping() { document.getElementById("typingIndicator")?.remove(); }

// ── History sidebar ─────────────────────────────────
function historyItem(message, response, intent) {
    const item = document.createElement("div");
    item.className = "history-item";
    const icon = INTENT_MAP[(intent || "").toLowerCase()]?.icon || "💬";
    item.textContent = `${icon} ${message.substring(0, 32)}${message.length > 32 ? "..." : ""}`;
    item.onclick = () => loadConversation(message, response, intent);
    return item;
}

function addHistoryItem(message, response, intent) {
    const list = document.getElementById("historyList");
    list.insertBefore(historyItem(message, response, intent), list.firstChild);
}

function loadConversation(message, response, intent) {
    showChatPage();
    document.getElementById("messages").innerHTML = "";
    addMessage(message, "user");
    addMessage(response, "ai", intent);
    closeSidebar();
}

async function loadSidebarHistory() {
    if (!token) return;
    try {
        const res = await fetch(`${API}/api/history?token=${encodeURIComponent(token)}`);
        if (res.status === 401) {
            // Token expired or server secret changed: log out quietly.
            logout();
            return;
        }
        const data = await res.json();
        if (data.status === "ok" && data.history) {
            const list = document.getElementById("historyList");
            list.innerHTML = "";
            [...data.history].reverse().forEach(h => list.appendChild(historyItem(h.message, h.response, h.intent)));
        }
    } catch (e) {
        console.log("History load error:", e);
    }
}

// ── Input ───────────────────────────────────────────
function setupInput() {
    const inp = document.getElementById("msgInput");
    inp.addEventListener("keydown", e => {
        if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendMessage(); }
    });
    inp.addEventListener("input", () => {
        inp.style.height = "auto";
        inp.style.height = Math.min(inp.scrollHeight, 120) + "px";
    });
}

// ── Auth ────────────────────────────────────────────
// showLogin / showReg / guestMode are defined inline in index.html.
function handleAuthClick() { token ? confirmLogout() : showAuthModal(); }

function showAuthModal() {
    showLogin();
    document.getElementById("authModal").classList.add("show");
}

function closeModal() {
    document.getElementById("authModal").classList.remove("show");
    document.getElementById("li-err").textContent = "";
    document.getElementById("rg-err").textContent = "";
}

async function doLogin() {
    const u = document.getElementById("li-user").value.trim();
    const p = document.getElementById("li-pass").value;
    const err = document.getElementById("li-err");
    if (!u || !p) { err.textContent = "Please fill all fields!"; return; }
    err.textContent = "Logging in...";
    try {
        const res = await fetch(`${API}/api/login`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ username: u, password: p }),
        });
        const data = await res.json();
        if (data.status === "ok") {
            token = data.token;
            username = data.username;
            guestHistory = [];
            localStorage.setItem("hc_token", token);
            localStorage.setItem("hc_username", username);
            updateUI();
            closeModal();
            loadSidebarHistory();
            showToast(`Welcome back ${username}! 👋`);
        } else {
            err.textContent = data.detail || "Invalid credentials!";
        }
    } catch {
        err.textContent = "Server connection error!";
    }
}

async function doRegister() {
    const u = document.getElementById("rg-user").value.trim();
    const e = document.getElementById("rg-email").value.trim();
    const p = document.getElementById("rg-pass").value;
    const err = document.getElementById("rg-err");
    if (!u || !e || !p) { err.textContent = "Please fill all fields!"; return; }
    if (u.length < 3) { err.textContent = "Username min 3 characters!"; return; }
    if (p.length < 6) { err.textContent = "Password min 6 characters!"; return; }
    err.textContent = "Creating account...";
    try {
        const res = await fetch(`${API}/api/register`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ username: u, email: e, password: p }),
        });
        const data = await res.json();
        if (data.status === "ok") {
            err.textContent = "";
            document.getElementById("li-user").value = u;
            showLogin();
            showToast("Account created! Please login. ✅");
        } else {
            err.textContent = typeof data.detail === "string" ? data.detail : "Registration failed!";
        }
    } catch {
        err.textContent = "Server connection error!";
    }
}

function logout() {
    token = null;
    username = "Guest";
    localStorage.removeItem("hc_token");
    localStorage.removeItem("authToken");
    localStorage.removeItem("hc_username");
    document.getElementById("historyList").innerHTML = "";
    updateUI();
}

function confirmLogout() {
    if (!confirm("Are you sure you want to logout?")) return;
    logout();
    newChat();
    showToast("Logged out successfully!");
}
