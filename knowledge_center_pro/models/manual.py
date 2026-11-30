"""Documentation builder: manuals made of chapters that reuse knowledge articles."""
from odoo import api, fields, models


class KcManual(models.Model):
    _name = 'kc.manual'
    _description = 'Knowledge Manual'
    _inherit = ['mail.thread']
    _order = 'sequence, name'

    name = fields.Char(required=True, tracking=True)
    sequence = fields.Integer(default=10)
    description = fields.Text()
    active = fields.Boolean(default=True)
    company_id = fields.Many2one('res.company', default=lambda s: s.env.company)
    line_ids = fields.One2many('kc.manual.line', 'manual_id', 'Chapters', copy=True)
    article_count = fields.Integer(compute='_compute_article_count')
    visibility = fields.Selection([('internal', 'Internal users'), ('portal', 'Portal users (customers, partners)'), ('public', 'Everyone (website)')],
                                  default='internal', required=True, tracking=True)
    group_ids = fields.Many2many('res.groups', string='Restrict to groups',
                                 help='Only internal users of these groups can open the manual. Empty = all readers.')
    tag_ids = fields.Many2many('kc.tag', string='Fill from tags', help='Use "Add tagged articles" to append every published article with these tags.')

    @api.depends('line_ids.article_id')
    def _compute_article_count(self):
        for m in self:
            m.article_count = len(m.line_ids.mapped('article_id'))

    def action_add_tagged(self):
        for m in self:
            if not m.tag_ids:
                continue
            have = m.line_ids.mapped('article_id')
            arts = self.env['kc.article'].search([('tag_ids', 'in', m.tag_ids.ids), ('state', '=', 'published'),
                                                  ('is_template', '=', False), ('id', 'not in', have.ids)], order='section_id, name')
            seq = max(m.line_ids.mapped('sequence') or [0])
            m.line_ids = [(0, 0, {'article_id': a.id, 'sequence': seq + i + 1}) for i, a in enumerate(arts)]
        return True

    def action_print(self):
        return self.env.ref('knowledge_center_pro.kc_manual_report').report_action(self)

    def _kc_chapters(self):
        """[(number, line)] with 1, 1.1 style numbering; sections start a new top number."""
        self.ensure_one()
        res, top, sub = [], 0, 0
        for line in self.line_ids.sorted('sequence'):
            if line.display_type == 'line_section':
                top, sub = top + 1, 0
                res.append(('%s' % top, line))
            else:
                sub += 1
                res.append(('%s.%s' % (top, sub) if top else '%s' % sub, line))
        return res

    @api.model
    def _kc_portal_domain(self, user=None):
        user = user or self.env.user
        levels = ['public'] if user._is_public() else ['public', 'portal'] + (['internal'] if not user.share else [])
        return [('visibility', 'in', levels)]


class KcManualLine(models.Model):
    _name = 'kc.manual.line'
    _description = 'Manual Chapter'
    _order = 'sequence, id'

    manual_id = fields.Many2one('kc.manual', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(default=10)
    display_type = fields.Selection([('line_section', 'Section')])
    article_id = fields.Many2one('kc.article', ondelete='cascade', domain=[('is_template', '=', False)])
    name = fields.Char('Title', help='Leave empty to use the article title.')
    title = fields.Char(compute='_compute_title')

    @api.depends('name', 'article_id.name')
    def _compute_title(self):
        for l in self:
            l.title = l.name or l.article_id.name or ''


class KcArticle(models.Model):
    _inherit = 'kc.article'

    manual_line_ids = fields.One2many('kc.manual.line', 'article_id')
    manual_count = fields.Integer(compute='_compute_manual_count')

    def _compute_manual_count(self):
        for a in self:
            a.manual_count = len(a.manual_line_ids.mapped('manual_id'))
