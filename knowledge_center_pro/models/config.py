"""Navigation structure of the knowledge base: section tree, tag tree and article types."""
from odoo import api, fields, models


class KcSection(models.Model):
    _name = 'kc.section'
    _description = 'Knowledge Section'
    _parent_store = True
    _order = 'sequence, name'
    _rec_name = 'complete_name'

    name = fields.Char(required=True, translate=True)
    complete_name = fields.Char(compute='_compute_complete_name', recursive=True, store=True)
    parent_id = fields.Many2one('kc.section', 'Parent Section', index=True, ondelete='cascade')
    parent_path = fields.Char(index=True)
    child_ids = fields.One2many('kc.section', 'parent_id')
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    description = fields.Text(translate=True)
    company_id = fields.Many2one('res.company')
    article_ids = fields.One2many('kc.article', 'section_id')
    article_count = fields.Integer(compute='_compute_article_count')

    @api.depends('name', 'parent_id.complete_name')
    def _compute_complete_name(self):
        for s in self:
            s.complete_name = '%s / %s' % (s.parent_id.complete_name, s.name) if s.parent_id else s.name

    def _compute_article_count(self):
        data = {self.browse(g['section_id'][0]): g['section_id_count'] for g in self.env['kc.article'].read_group([('section_id', 'child_of', self.ids)], ['section_id'], ['section_id'])}
        for s in self:
            s.article_count = sum(n for sec, n in data.items() if sec.parent_path.startswith(s.parent_path))

    def action_view_articles(self):
        action = self.env['ir.actions.act_window']._for_xml_id('knowledge_center_pro.kc_article_action')
        action['domain'] = [('section_id', 'child_of', self.id)]
        return action


class KcTag(models.Model):
    _name = 'kc.tag'
    _description = 'Knowledge Tag'
    _parent_store = True
    _order = 'sequence, name'
    _rec_name = 'complete_name'

    name = fields.Char(required=True, translate=True)
    complete_name = fields.Char(compute='_compute_complete_name', recursive=True, store=True)
    parent_id = fields.Many2one('kc.tag', 'Parent Tag', index=True, ondelete='cascade')
    parent_path = fields.Char(index=True)
    sequence = fields.Integer(default=10)
    color = fields.Integer()
    active = fields.Boolean(default=True)

    @api.depends('name', 'parent_id.complete_name')
    def _compute_complete_name(self):
        for t in self:
            t.complete_name = '%s / %s' % (t.parent_id.complete_name, t.name) if t.parent_id else t.name


class KcType(models.Model):
    _name = 'kc.type'
    _description = 'Knowledge Article Type'
    _order = 'sequence, name'

    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
