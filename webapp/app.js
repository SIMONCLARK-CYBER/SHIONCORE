
const modules = [
    "GRAPH",
    "DOWNLOAD",
    "MEMORY",
    "FLOW",
    "VAULT",
    "RADAR",
    "LAB",
    "AGENTS"
];

const container = document.getElementById("modules");

modules.forEach(name => {
    const card = document.createElement("div");
    card.className = "module";
    card.textContent = name;
    container.appendChild(card);
});

