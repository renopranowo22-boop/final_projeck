function toggleDarkMode() {
    document.body.classList.toggle("dark-mode");
}

function checkEnter(event) {
    if (event.key === "Enter") {
        send();
    }
}

function send() {
    const msgInput = document.getElementById("message");
    const mode = document.getElementById("mode").value;
    const msg = msgInput.value.trim();
    const chatlog = document.getElementById("chatlog");
    const loading = document.getElementById("loading");

    if (msg === '') return;

    // Tampilkan pesan pengguna
    const userMessage = document.createElement("div");
    userMessage.className = "message user";
    userMessage.textContent = msg;
    chatlog.appendChild(userMessage);
    chatlog.scrollTop = chatlog.scrollHeight;

    msgInput.value = "";
    loading.style.display = "block";

    fetch(`/${mode}`, {
        method: "POST",
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        body: `message=${encodeURIComponent(msg)}`
    })
    .then(response => response.json())
    .then(data => {
        const botMessage = document.createElement("div");
        botMessage.className = "message bot";
        botMessage.textContent = data.reply;
        chatlog.appendChild(botMessage);
        chatlog.scrollTop = chatlog.scrollHeight;
    })
    .catch(() => {
        const errorMsg = document.createElement("div");
        errorMsg.className = "message bot";
        errorMsg.textContent = "⚠️ Gagal menghubungi server.";
        chatlog.appendChild(errorMsg);
        chatlog.scrollTop = chatlog.scrollHeight;
    })
    .finally(() => {
        loading.style.display = "none";
    });
}
