/* Building blocks for Odoo 14-17 (no OWL): drag a block from the bar into the article text, or click it to insert at the cursor.
   The bar is rendered by the server (field kc_block_palette); blocks go through the editor's paste handling when possible. */
(function () {
    "use strict";
    var KC = "application/x-kc-block";
    var saved = null;

    function editable() {
        return document.querySelector(".o_kc_body .odoo-editor-editable, .o_kc_body .note-editable, .o_kc_body [contenteditable='true']");
    }
    function block(el) {
        return el && el.closest ? el.closest(".o_kc_block[data-kc-html]") : null;
    }
    function caretToEnd(ed) {
        var sel = document.getSelection();
        if (!sel.rangeCount || !ed.contains(sel.anchorNode)) {
            var r = document.createRange();
            r.selectNodeContents(ed);
            r.collapse(false);
            sel.removeAllRanges();
            sel.addRange(r);
        }
    }
    function insert(ed, html) {
        var before = ed.innerHTML;
        try {
            var dt = new DataTransfer();
            dt.setData("text/odoo-editor", "<p><br></p>" + html);
            dt.setData("application/vnd.odoo.odoo-editor", "<p><br></p>" + html);
            dt.setData("text/html", html);
            dt.setData("text/plain", "");
            ed.dispatchEvent(new ClipboardEvent("paste", { clipboardData: dt, bubbles: true, cancelable: true }));
        } catch (e) { /* old browser: fall back below */ }
        if (ed.innerHTML === before) {
            document.execCommand("insertHTML", false, html);
        }
        ed.dispatchEvent(new Event("input", { bubbles: true }));
    }
    document.addEventListener("mousedown", function (ev) {
        if (!block(ev.target)) { return; }
        var ed = editable(), sel = document.getSelection();
        saved = ed && sel.rangeCount && ed.contains(sel.anchorNode) ? sel.getRangeAt(0).cloneRange() : null;
    }, true);
    document.addEventListener("click", function (ev) {
        var b = block(ev.target), ed = editable();
        if (!b || !ed) { return; }
        ev.preventDefault();
        ed.focus();
        if (saved && ed.contains(saved.startContainer)) {
            var sel = document.getSelection();
            sel.removeAllRanges();
            sel.addRange(saved);
        } else {
            caretToEnd(ed);
        }
        insert(ed, b.dataset.kcHtml);
    }, true);
    document.addEventListener("dragstart", function (ev) {
        var b = block(ev.target);
        if (!b) { return; }
        ev.dataTransfer.setData(KC, b.dataset.kcHtml);
        ev.dataTransfer.setData("text/plain", b.textContent.trim());
        ev.dataTransfer.effectAllowed = "copy";
    }, true);
    function isKc(ev, ed) {
        var types = ev.dataTransfer && ev.dataTransfer.types;
        return types && Array.prototype.indexOf.call(types, KC) >= 0 && ed && ed.contains(ev.target);
    }
    document.addEventListener("dragover", function (ev) {
        if (isKc(ev, editable())) { ev.preventDefault(); ev.dataTransfer.dropEffect = "copy"; }
    }, true);
    document.addEventListener("drop", function (ev) {
        var ed = editable();
        if (!isKc(ev, ed)) { return; }
        ev.preventDefault();
        ev.stopImmediatePropagation();
        var r = document.caretRangeFromPoint ? document.caretRangeFromPoint(ev.clientX, ev.clientY) : null;
        ed.focus();
        var sel = document.getSelection();
        if (r && ed.contains(r.startContainer)) {
            sel.removeAllRanges();
            sel.addRange(r);
        } else {
            caretToEnd(ed);
        }
        insert(ed, ev.dataTransfer.getData(KC));
    }, true);
})();
