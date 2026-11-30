"""Building blocks: reusable content pieces dragged (18+) or inserted (all versions) into articles."""
from odoo import api, fields, models


class KcBlock(models.Model):
    _name = 'kc.block'
    _description = 'Knowledge Building Block'
    _order = 'sequence, id'

    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    category = fields.Selection([('text', 'Text'), ('layout', 'Layout'), ('callout', 'Callout'), ('list', 'Lists'), ('media', 'Media')],
                                default='text', required=True)
    icon = fields.Char(default='fa-square-o', help='Font Awesome icon, e.g. fa-columns')
    html = fields.Html('Content', sanitize_style=True, translate=True)
    active = fields.Boolean(default=True)


class KcBlockInsert(models.TransientModel):
    _name = 'kc.block.insert'
    _description = 'Insert Building Block'

    article_id = fields.Many2one('kc.article', required=True)
    block_id = fields.Many2one('kc.block', required=True)
    preview = fields.Html(related='block_id.html')
    position = fields.Selection([('end', 'At the end'), ('start', 'At the start')], default='end', required=True)

    def action_insert(self):
        self.ensure_one()
        body, block = self.article_id.body or '', self.block_id.html or ''
        self.article_id.body = (block + body) if self.position == 'start' else (body + block)
        return {'type': 'ir.actions.act_window_close'}


class KcArticle(models.Model):
    _inherit = 'kc.article'

    # Odoo 14-17: the block bar is rendered from this field and static/legacy/kc_blocks.js handles drag, drop and click
    kc_block_palette = fields.Html(compute='_compute_kc_block_palette', sanitize=False)

    @api.depends('name')
    def _compute_kc_block_palette(self):
        from markupsafe import Markup, escape
        blocks = self.env['kc.block'].search([])
        items = Markup('').join(
            Markup('<span class="o_kc_block btn btn-sm btn-outline-secondary me-1 mb-1 mr-1" draggable="true" title="%s" data-kc-html="%s">'
                   '<i class="fa %s"></i> %s</span>') % (b.name, str(b.html or ''), b.icon or 'fa-square-o', b.name) for b in blocks)
        html = Markup('<div class="o_kc_blocks mb-2 p-2 border rounded bg-light"><div class="small text-muted mb-1">'
                      '<i class="fa fa-th-large"></i> <b>Building blocks</b>: drag one into the text, or click it to insert at the cursor.</div>'
                      '%s</div>') % items if blocks else False
        for a in self:
            a.kc_block_palette = html

    def action_insert_block(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': 'Insert a building block', 'res_model': 'kc.block.insert',
                'view_mode': 'form', 'target': 'new', 'context': {'default_article_id': self.id}}
