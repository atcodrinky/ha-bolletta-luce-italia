const CARD_VERSION = "0.6.1";

const DEFAULTS = {
  title: "Bolletta luce",
  show_contract: true,
  show_charts: true,
  show_bands: true,
  show_costs: true,
  show_arera: true,
  show_ev: true,
  accent_color: "var(--primary-color)",
};

const fmt = (value, digits = 2) => {
  const number = Number(value);
  if (!Number.isFinite(number)) return "—";
  return new Intl.NumberFormat("it-IT", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(number);
};

const formatDate = (value) => {
  const match = String(value || "").match(/^(\d{4})-(\d{2})-(\d{2})$/);
  return match ? `${match[3]}/${match[2]}/${match[1]}` : value || "—";
};

const formatMonth = (value) => {
  const match = String(value || "").match(/^(\d{4})-(\d{2})$/);
  if (!match) return value || "—";
  return new Intl.DateTimeFormat("it-IT", {
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(Date.UTC(Number(match[1]), Number(match[2]) - 1, 1)));
};

const formatDateTime = (value) => {
  if (!value) return "Non ancora disponibile";
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return String(value);
  return parsed.toLocaleString("it-IT", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
};

const esc = (value) =>
  String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");

const validColor = (value) => {
  const color = String(value || "").trim();
  if (/^#[0-9a-f]{3,8}$/i.test(color)) return color;
  if (/^[a-z]+$/i.test(color)) return color;
  if (/^var\(--[a-z0-9-]+\)$/i.test(color)) return color;
  return DEFAULTS.accent_color;
};

class BollettaLuceItaliaCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._expanded = false;
  }

  static getConfigElement() {
    return document.createElement("bolletta-luce-italia-card-editor");
  }

  static getStubConfig(hass, entities) {
    const candidates = entities || Object.keys(hass?.states || {});
    const entity =
      candidates.find((id) => {
        const state = hass.states[id];
        return (
          id.startsWith("sensor.") &&
          state?.attributes?.month &&
          state?.attributes?.energy_total !== undefined &&
          state?.attributes?.active_contract
        );
      }) || "";
    return { entity, ...DEFAULTS };
  }

  setConfig(config) {
    if (!config?.entity) {
      throw new Error("Seleziona il sensore Riepilogo bolletta");
    }
    this._config = { ...DEFAULTS, ...config };
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  getCardSize() {
    return this._expanded ? 7 : 3;
  }

  _history(attributes) {
    const currentKey = String(attributes.month || "");
    const currentYear = Number(currentKey.slice(0, 4)) || new Date().getFullYear();
    const invoices = attributes.invoice_archive || {};
    const estimates = attributes.estimate_archive || {};
    return Array.from({ length: 12 }, (_, index) => {
      const month = index + 1;
      const key = `${currentYear}-${String(month).padStart(2, "0")}`;
      const invoice = invoices[key] || {};
      const estimate = estimates[key] || {};
      const source = Object.keys(invoice).length ? invoice : estimate;
      const current = key === currentKey;
      const value = (name) => {
        const selected = current ? attributes[name] : source[name];
        const number = Number(selected);
        return Number.isFinite(number) ? number : 0;
      };
      const invoiceTotal = Number(
        invoice.amount_due ?? invoice.total ?? invoice.energy_bill_total
      );
      const estimatedTotal = Number(
        current ? attributes.estimate : estimate.estimate
      );
      return {
        key,
        label: new Intl.DateTimeFormat("it-IT", {
          month: "short",
          timeZone: "UTC",
        }).format(new Date(Date.UTC(currentYear, index, 1))).replace(".", ""),
        f1: value("energy_f1"),
        f2: value("energy_f2"),
        f3: value("energy_f3"),
        total: Number.isFinite(invoiceTotal)
          ? invoiceTotal
          : Number.isFinite(estimatedTotal) ? estimatedTotal : 0,
        hasData:
          current ||
          Object.keys(invoice).length > 0 ||
          Object.keys(estimate).length > 0,
      };
    });
  }

  _charts(attributes) {
    const data = this._history(attributes);
    const energyMax = Math.max(
      1,
      ...data.map((item) => item.f1 + item.f2 + item.f3)
    );
    const billMax = Math.max(1, ...data.map((item) => item.total));
    const chartHeight = 130;
    const baseline = 155;
    const x = (index) => 28 + index * 52;
    const barWidth = 28;
    const energyBars = data.map((item, index) => {
      if (!item.hasData) return "";
      const h1 = item.f1 / energyMax * chartHeight;
      const h2 = item.f2 / energyMax * chartHeight;
      const h3 = item.f3 / energyMax * chartHeight;
      const total = item.f1 + item.f2 + item.f3;
      return `
        <g>
          <title>${esc(item.label)}: F1 ${fmt(item.f1, 1)} kWh, F2 ${fmt(item.f2, 1)} kWh, F3 ${fmt(item.f3, 1)} kWh</title>
          <rect x="${x(index)}" y="${baseline - h1}" width="${barWidth}" height="${h1}" fill="#ff9800"/>
          <rect x="${x(index)}" y="${baseline - h1 - h2}" width="${barWidth}" height="${h2}" fill="#3498db"/>
          <rect x="${x(index)}" y="${baseline - h1 - h2 - h3}" width="${barWidth}" height="${h3}" fill="#ef493b"/>
          <text x="${x(index) + barWidth / 2}" y="${Math.max(12, baseline - h1 - h2 - h3 - 5)}" text-anchor="middle" class="chart-value">${Math.round(total)}</text>
          <text x="${x(index) + barWidth / 2}" y="178" text-anchor="middle" class="chart-label">${esc(item.label)}</text>
        </g>`;
    }).join("");
    const billBars = data.map((item, index) => {
      if (!item.hasData || item.total <= 0) return "";
      const height = item.total / billMax * chartHeight;
      return `
        <g>
          <title>${esc(item.label)}: ${fmt(item.total)} €</title>
          <rect x="${x(index)}" y="${baseline - height}" width="${barWidth}" height="${height}" rx="3" fill="var(--bli-accent)"/>
          <text x="${x(index) + barWidth / 2}" y="${Math.max(12, baseline - height - 5)}" text-anchor="middle" class="chart-value">${Math.round(item.total)}</text>
          <text x="${x(index) + barWidth / 2}" y="178" text-anchor="middle" class="chart-label">${esc(item.label)}</text>
        </g>`;
    }).join("");

    return `
      <section class="charts">
        <h3>Consumi mensili per fascia</h3>
        <div class="legend">
          <span><i class="f1"></i>F1</span>
          <span><i class="f2"></i>F2</span>
          <span><i class="f3"></i>F3</span>
        </div>
        <svg viewBox="0 0 680 190" role="img" aria-label="Consumi mensili F1 F2 F3">
          <line x1="20" y1="${baseline}" x2="670" y2="${baseline}" class="axis"/>
          ${energyBars}
        </svg>
        <h3 class="chart-second">Totale bolletta mensile</h3>
        <svg viewBox="0 0 680 190" role="img" aria-label="Totale bollette mensili">
          <line x1="20" y1="${baseline}" x2="670" y2="${baseline}" class="axis"/>
          ${billBars}
        </svg>
      </section>`;
  }

  _metric(icon, label, value, unit = "") {
    return `
      <div class="metric">
        <ha-icon icon="${icon}"></ha-icon>
        <div>
          <span>${esc(label)}</span>
          <strong>${esc(value)}${unit ? ` <small>${esc(unit)}</small>` : ""}</strong>
        </div>
      </div>`;
  }

  _row(label, value, emphasis = false) {
    return `
      <div class="row ${emphasis ? "emphasis" : ""}">
        <span>${esc(label)}</span><strong>${esc(value)}</strong>
      </div>`;
  }

  _render() {
    if (!this.shadowRoot || !this._config || !this._hass) return;
    const entity = this._hass.states[this._config.entity];
    if (!entity) {
      this.shadowRoot.innerHTML = `
        <ha-card><div class="error">
          Entità non trovata: ${esc(this._config.entity)}
        </div></ha-card>`;
      return;
    }

    const a = entity.attributes || {};
    const unavailable = ["unknown", "unavailable"].includes(entity.state);
    const total = unavailable ? "—" : fmt(entity.state);
    const energy = fmt(a.energy_total, 1);
    const effective = fmt(a.effective_price, 4);
    const expiry = a.contract_expiry_status;
    const days = Number(a.contract_days_to_expiry);
    const expiryClass =
      expiry === "scaduto" ? "danger" :
      expiry === "in_scadenza" ? "warning" : "";
    const expiryText =
      expiry === "scaduto" ? "Contratto scaduto" :
      expiry === "in_scadenza" && Number.isFinite(days)
        ? `Scadenza tra ${days} giorni`
        : a.contract_valid_until
          ? `Scadenza ${formatDate(a.contract_valid_until)}`
          : "Scadenza non configurata";

    const bands = [1, 2, 3].map((band) => this._row(
      `F${band} · ${fmt(a[`energy_f${band}`], 1)} kWh · ${fmt(a[`unit_price_f${band}`], 4)} €/kWh`,
      `${fmt(a[`cost_f${band}`])} €`
    )).join("");

    const costs = [
      ["Materia energia", a.matter],
      ["Rete e oneri", a.network_cost],
      ["Quote fisse", a.fixed_cost],
      ["Accise", a.excise],
      ["IVA", a.vat],
      ["Canone RAI", a.rai],
    ].map(([label, value]) => this._row(label, `${fmt(value)} €`)).join("");

    const evVisible =
      this._config.show_ev &&
      (Number(a.ev_grid_energy) > 0 || Number(a.ev_pv_energy) > 0);
    const details = `
      <div class="details ${this._expanded ? "open" : ""}">
        ${this._config.show_charts ? this._charts(a) : ""}
        ${this._config.show_bands ? `
          <section><h3>Fasce</h3>${bands}</section>` : ""}
        ${this._config.show_costs ? `
          <section><h3>Dettaglio costi</h3>${costs}</section>` : ""}
        ${this._config.show_contract ? `
          <section>
            <h3>Contratto</h3>
            ${this._row("Fornitore", a.contract_provider || "—")}
            ${this._row("Offerta", a.contract_offer || "—")}
            ${this._row("Decorrenza", formatDate(a.contract_valid_from))}
            ${this._row("Stato", expiryText)}
          </section>` : ""}
        ${this._config.show_arera ? `
          <section>
            <h3>Componenti ARERA</h3>
            ${this._row("Periodo applicato", a.arera_period ? formatMonth(a.arera_period) : "Valori manuali")}
            ${this._row(
              "Ultimo aggiornamento",
              formatDateTime(a.arera_last_success)
            )}
          </section>` : ""}
        ${evVisible ? `
          <section>
            <h3>Ricarica auto</h3>
            ${this._row("Energia da rete", `${fmt(a.ev_grid_energy, 1)} kWh`)}
            ${this._row("Energia da fotovoltaico", `${fmt(a.ev_pv_energy, 1)} kWh`)}
            ${this._row("Quota bolletta", `${fmt(a.ev_cost)} €`, true)}
          </section>` : ""}
      </div>`;

    this.shadowRoot.innerHTML = `
      <style>
        :host { --bli-accent: ${validColor(this._config.accent_color)}; }
        ha-card { overflow: hidden; }
        .card { padding: 18px; }
        .top { display:flex; align-items:center; gap:12px; }
        .top .icon {
          display:grid; place-items:center; width:44px; height:44px;
          border-radius:14px; color:var(--text-primary-color);
          background:color-mix(in srgb, var(--bli-accent) 22%, transparent);
        }
        .top .icon img { width:44px; height:44px; object-fit:contain; }
        .heading { min-width:0; flex:1; }
        .heading h2 {
          margin:0; font-size:18px; white-space:nowrap;
          overflow:hidden; text-overflow:ellipsis;
        }
        .heading p {
          margin:3px 0 0; color:var(--secondary-text-color);
          white-space:nowrap; overflow:hidden; text-overflow:ellipsis;
        }
        .total { margin:22px 0 18px; text-align:center; }
        .total strong { display:block; font-size:42px; line-height:1; }
        .total strong span { font-size:22px; color:var(--secondary-text-color); }
        .total small {
          display:block; margin-top:8px; color:var(--secondary-text-color);
        }
        .metrics {
          display:grid; grid-template-columns:repeat(3, 1fr);
          gap:8px; padding-top:14px;
          border-top:1px solid var(--divider-color);
        }
        .metric {
          min-width:0; display:flex; align-items:center; gap:8px;
          padding:9px; border-radius:10px;
          background:var(--secondary-background-color);
        }
        .metric ha-icon { --mdc-icon-size:20px; color:var(--bli-accent); }
        .metric span, .metric strong { display:block; }
        .metric span {
          font-size:11px; color:var(--secondary-text-color);
          white-space:nowrap; overflow:hidden; text-overflow:ellipsis;
        }
        .metric strong { margin-top:2px; font-size:14px; }
        .metric small { font-size:11px; font-weight:500; }
        .status {
          margin-top:12px; padding:8px 11px; border-radius:9px;
          color:var(--secondary-text-color);
          background:var(--secondary-background-color);
        }
        .status.warning { color:var(--warning-color, #f39c12); }
        .status.danger { color:var(--error-color); }
        button {
          width:100%; margin-top:12px; padding:10px;
          display:flex; justify-content:center; align-items:center; gap:6px;
          border:0; border-radius:10px; cursor:pointer;
          color:var(--primary-text-color);
          background:transparent; font:inherit;
        }
        button:hover { background:var(--secondary-background-color); }
        button ha-icon {
          transition:transform .2s ease;
          transform:rotate(${this._expanded ? "180deg" : "0deg"});
        }
        .details { display:none; }
        .details.open { display:block; }
        section {
          margin-top:14px; padding-top:12px;
          border-top:1px solid var(--divider-color);
        }
        h3 { margin:0 0 8px; font-size:14px; }
        .row {
          display:flex; justify-content:space-between; gap:14px;
          padding:6px 0; color:var(--secondary-text-color);
        }
        .row strong { color:var(--primary-text-color); text-align:right; }
        .row.emphasis { font-size:16px; }
        .charts svg { width:100%; height:auto; overflow:visible; }
        .axis { stroke:var(--divider-color); stroke-width:2; }
        .chart-label {
          fill:var(--secondary-text-color); font-size:12px;
        }
        .chart-value {
          fill:var(--primary-text-color); font-size:11px; font-weight:700;
        }
        .legend {
          display:flex; justify-content:center; gap:14px;
          margin:4px 0 2px; color:var(--secondary-text-color);
          font-size:12px;
        }
        .legend span { display:flex; align-items:center; gap:4px; }
        .legend i { width:10px; height:10px; border-radius:50%; }
        .legend .f1 { background:#ff9800; }
        .legend .f2 { background:#3498db; }
        .legend .f3 { background:#ef493b; }
        .chart-second { margin-top:14px; }
        .error { padding:20px; color:var(--error-color); }
        @media (max-width: 420px) {
          .metrics { grid-template-columns:1fr; }
          .metric { padding:8px 10px; }
        }
      </style>
      <ha-card>
        <div class="card">
          <div class="top">
            <div class="icon"><img src="/bolletta_luce_italia/icon.png" alt=""></div>
            <div class="heading">
              <h2>${esc(this._config.title)}</h2>
              <p>${esc(a.active_contract || a.contract_provider || "")}</p>
            </div>
          </div>
          <div class="total">
            <strong><span>€</span> ${total}</strong>
            <small>Stima del mese · ${esc(formatMonth(a.month))}</small>
          </div>
          <div class="metrics">
            ${this._metric("mdi:lightning-bolt", "Consumi", energy, "kWh")}
            ${this._metric("mdi:cash", "Costo medio", effective, "€/kWh")}
            ${this._metric("mdi:calendar-month", "Quote fisse", fmt(a.fixed_cost), "€")}
          </div>
          ${this._config.show_contract ? `
            <div class="status ${expiryClass}">${esc(expiryText)}</div>` : ""}
          <button type="button" aria-expanded="${this._expanded}">
            ${this._expanded ? "Nascondi dettagli" : "Mostra dettagli"}
            <ha-icon icon="mdi:chevron-down"></ha-icon>
          </button>
          ${details}
        </div>
      </ha-card>`;

    this.shadowRoot.querySelector("button")?.addEventListener("click", () => {
      this._expanded = !this._expanded;
      this._render();
    });
  }
}

class BollettaLuceItaliaCardEditor extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
  }

  set hass(hass) {
    this._hass = hass;
    const form = this.shadowRoot.querySelector("ha-form");
    if (form) form.hass = hass;
    else this._updateForm();
  }

  setConfig(config) {
    const nextConfig = { ...DEFAULTS, ...config };
    const unchanged =
      JSON.stringify(nextConfig) === JSON.stringify(this._config);
    this._config = nextConfig;
    if (!unchanged) this._updateForm();
  }

  _updateForm() {
    if (!this._hass || !this._config) return;
    let form = this.shadowRoot.querySelector("ha-form");
    if (form) {
      form.hass = this._hass;
      form.data = this._config;
      return;
    }
    this.shadowRoot.innerHTML = `<ha-form></ha-form>`;
    form = this.shadowRoot.querySelector("ha-form");
    form.hass = this._hass;
    form.data = this._config;
    form.schema = [
      {
        name: "entity",
        required: true,
        selector: { entity: { domain: "sensor" } },
      },
      { name: "title", selector: { text: {} } },
      { name: "show_contract", selector: { boolean: {} } },
      { name: "show_charts", selector: { boolean: {} } },
      { name: "show_bands", selector: { boolean: {} } },
      { name: "show_costs", selector: { boolean: {} } },
      { name: "show_arera", selector: { boolean: {} } },
      { name: "show_ev", selector: { boolean: {} } },
      { name: "accent_color", selector: { text: {} } },
    ];
    const labels = {
      entity: "Sensore Riepilogo bolletta",
      title: "Titolo",
      show_contract: "Mostra contratto e scadenza",
      show_charts: "Mostra grafici mensili dell’anno",
      show_bands: "Mostra dettaglio F1, F2 e F3",
      show_costs: "Mostra dettaglio dei costi",
      show_arera: "Mostra aggiornamento ARERA",
      show_ev: "Mostra ricarica auto quando presente",
      accent_color: "Colore principale",
    };
    form.computeLabel = (schema) => labels[schema.name] || schema.name;
    form.addEventListener("value-changed", (event) => {
      this._config = event.detail.value;
      this.dispatchEvent(new CustomEvent("config-changed", {
        detail: { config: this._config },
        bubbles: true,
        composed: true,
      }));
    });
  }
}

if (!customElements.get("bolletta-luce-italia-card")) {
  customElements.define(
    "bolletta-luce-italia-card",
    BollettaLuceItaliaCard
  );
}
if (!customElements.get("bolletta-luce-italia-card-editor")) {
  customElements.define(
    "bolletta-luce-italia-card-editor",
    BollettaLuceItaliaCardEditor
  );
}

window.customCards = window.customCards || [];
if (!window.customCards.some((card) => card.type === "bolletta-luce-italia-card")) {
  window.customCards.push({
    type: "bolletta-luce-italia-card",
    name: "Bolletta Luce Italia",
    description: "Riepilogo semplice ed espandibile della bolletta elettrica.",
    preview: true,
    documentationURL:
      "https://github.com/atcodrinky/ha-bolletta-luce-italia",
  });
}

console.info(
  `%c BOLLETTA LUCE ITALIA CARD %c v${CARD_VERSION} `,
  "color:white;background:#03a9f4;font-weight:700;",
  "color:#03a9f4;background:white;font-weight:700;"
);
