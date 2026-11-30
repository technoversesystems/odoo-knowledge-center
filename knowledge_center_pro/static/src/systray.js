import { Component, useState } from "@odoo/owl";
import { Dropdown } from "@web/core/dropdown/dropdown";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

// Knowledge in the top bar: articles for the document type on screen + quick search, from any app.
export class KcSystray extends Component {
    static template = "knowledge_center_pro.Systray";
    static components = { Dropdown };
    static props = {};

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = useState({ query: "", items: [], related: [] });
    }

    async onOpened() {
        const model = this.action.currentController?.props?.resModel;
        this.state.related = model && model !== "kc.article" ? await this.orm.call("kc.article", "kc_for_model", [model]) : [];
        await this.search();
    }

    async search() {
        this.state.items = await this.orm.call("kc.article", "kc_quick_search", [this.state.query]);
    }

    onInput(ev) {
        this.state.query = ev.target.value;
        clearTimeout(this._t);
        this._t = setTimeout(() => this.search(), 250);
    }

    open(id) {
        this.action.doAction({ type: "ir.actions.act_window", res_model: "kc.article", res_id: id, views: [[false, "form"]], target: "new" });
    }
}

registry.category("systray").add("knowledge_center_pro.systray", { Component: KcSystray }, { sequence: 30 });
