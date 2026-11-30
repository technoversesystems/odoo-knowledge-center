import { Component, onMounted, onWillStart, onWillUnmount, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardWidgetProps } from "@web/views/widgets/standard_widget_props";

const KC_TYPE = "application/x-kc-block";

// Building blocks bar above the article text: drag a block into the text, or click to insert it at the cursor.
// Blocks go through the editor's own paste handling, so undo/redo, sanitizing and saving work as usual.
export class KcBlocks extends Component {
    static template = "knowledge_center_pro.Blocks";
    static props = standardWidgetProps;

    setup() {
        this.orm = useService("orm");
        this.state = useState({ blocks: [], open: false });
        this.onDrop = this.onDrop.bind(this);
        this.onDragOver = this.onDragOver.bind(this);
        onWillStart(async () => {
            this.state.blocks = await this.orm.searchRead("kc.block", [], ["name", "html", "icon", "category"]);
        });
        onMounted(() => {
            document.addEventListener("dragover", this.onDragOver, true);
            document.addEventListener("drop", this.onDrop, true);
        });
        onWillUnmount(() => {
            document.removeEventListener("dragover", this.onDragOver, true);
            document.removeEventListener("drop", this.onDrop, true);
        });
    }

    get editable() {
        return document.querySelector(".o_kc_body .odoo-editor-editable, .o_kc_body [contenteditable='true']");
    }

    paste(html) {
        const editable = this.editable;
        if (!editable) {
            return;
        }
        const dt = new DataTransfer();
        // a leading empty paragraph merges into the current line, so the block itself stays a block
        dt.setData("application/vnd.odoo.odoo-editor", "<p><br></p>" + html);
        dt.setData("text/plain", "");
        editable.dispatchEvent(new ClipboardEvent("paste", { clipboardData: dt, bubbles: true, cancelable: true }));
    }

    saveSelection() {
        const sel = document.getSelection();
        const editable = this.editable;
        this.savedRange = sel.rangeCount && editable?.contains(sel.anchorNode) ? sel.getRangeAt(0).cloneRange() : null;
    }

    caretToEnd(editable) {
        const sel = document.getSelection();
        if (!sel.rangeCount || !editable.contains(sel.anchorNode)) {
            const range = document.createRange();
            range.selectNodeContents(editable);
            range.collapse(false);
            sel.removeAllRanges();
            sel.addRange(range);
        }
    }

    insert(block) {
        const editable = this.editable;
        if (!editable) {
            return;
        }
        editable.focus();
        if (this.savedRange && editable.contains(this.savedRange.startContainer)) {
            const sel = document.getSelection();
            sel.removeAllRanges();
            sel.addRange(this.savedRange);
        } else {
            this.caretToEnd(editable);
        }
        this.paste(block.html || "");
    }

    onDragStart(ev, block) {
        ev.dataTransfer.setData(KC_TYPE, String(block.id));
        ev.dataTransfer.setData("text/plain", block.name);
        ev.dataTransfer.effectAllowed = "copy";
    }

    onDragOver(ev) {
        if (ev.dataTransfer?.types?.includes(KC_TYPE) && this.editable?.contains(ev.target)) {
            ev.preventDefault();
            ev.dataTransfer.dropEffect = "copy";
        }
    }

    onDrop(ev) {
        const editable = this.editable;
        if (!ev.dataTransfer?.types?.includes(KC_TYPE) || !editable?.contains(ev.target)) {
            return;
        }
        ev.preventDefault();
        ev.stopImmediatePropagation();
        const block = this.state.blocks.find((b) => String(b.id) === ev.dataTransfer.getData(KC_TYPE));
        if (!block) {
            return;
        }
        const range = document.caretRangeFromPoint?.(ev.clientX, ev.clientY);
        if (range && editable.contains(range.startContainer)) {
            const sel = document.getSelection();
            sel.removeAllRanges();
            sel.addRange(range);
        } else {
            this.caretToEnd(editable);
        }
        editable.focus();
        this.paste(block.html || "");
    }
}

registry.category("view_widgets").add("kc_blocks", { component: KcBlocks });
