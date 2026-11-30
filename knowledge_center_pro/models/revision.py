"""Revision history (every saved change of title/content, with restore), templates and favorites."""
from odoo import _, api, fields, models
from odoo.exceptions import UserError


class KcArticleRevision(models.Model):
    _name = 'kc.article.revision'
    _description = 'Knowledge Article Revision'
    _order = 'id desc'

    article_id = fields.Many2one('kc.article', required=True, ondelete='cascade', index=True)
    number = fields.Integer('Revision', readonly=True)
    name = fields.Char('Title', readonly=True)
    body = fields.Html(readonly=True, sanitize=False)
    user_id = fields.Many2one('res.users', 'Changed by', readonly=True, default=lambda self: self.env.user)

    def action_restore(self):
        self.ensure_one()
        self.article_id.check_access_rights('write')
        self.article_id.check_access_rule('write')
        self.article_id.write({'name': self.name, 'body': self.body})
        self.article_id._message_log(body=_('Restored revision %s.', self.number))
        return {'type': 'ir.actions.act_window', 'res_model': 'kc.article', 'res_id': self.article_id.id, 'views': [(False, 'form')]}


class KcArticle(models.Model):
    _inherit = 'kc.article'

    revision_ids = fields.One2many('kc.article.revision', 'article_id', readonly=True)
    revision_count = fields.Integer(compute='_compute_revision_count')
    is_template = fields.Boolean('Template', index=True, copy=False)
    favorite_user_ids = fields.Many2many('res.users', 'kc_article_favorite_rel', 'article_id', 'user_id', copy=False)
    is_favorite = fields.Boolean('Favorite', compute='_compute_is_favorite', inverse='_inverse_is_favorite', search='_search_is_favorite')

    @api.depends('revision_ids')
    def _compute_revision_count(self):
        data = {self.browse(g['article_id'][0]): g['article_id_count'] for g in self.env['kc.article.revision'].read_group([('article_id', 'in', self.ids)], ['article_id'], ['article_id'])}
        for a in self:
            a.revision_count = data.get(a, 0)

    @api.depends_context('uid')
    @api.depends('favorite_user_ids')
    def _compute_is_favorite(self):
        for a in self:
            a.is_favorite = self.env.user in a.favorite_user_ids

    def _inverse_is_favorite(self):
        for a in self:
            a.sudo().favorite_user_ids = [(4 if a.is_favorite else 3, self.env.uid)]

    def _search_is_favorite(self, operator, value):
        if operator in ('in', 'not in'):  # Odoo 19 turns ('=', True) into ('in', [True])
            positive = (operator == 'in') == any(value)
        else:
            positive = (operator == '=') == bool(value)
        return [('favorite_user_ids', 'in' if positive else 'not in', [self.env.uid])]

    @api.model_create_multi
    def create(self, vals_list):
        articles = super().create(vals_list)
        articles._kc_snapshot()
        return articles

    def write(self, vals):
        res = super().write(vals)
        if 'name' in vals or 'body' in vals:
            self._kc_snapshot()
        return res

    def _kc_snapshot(self):
        """Store the current title and content as a new revision when they differ from the last one."""
        Rev = self.env['kc.article.revision'].sudo()
        for a in self:
            last = Rev.search([('article_id', '=', a.id)], limit=1)
            if last and last.name == a.name and (last.body or '') == (a.body or ''):
                continue
            Rev.create({'article_id': a.id, 'number': (last.number or 0) + 1, 'name': a.name, 'body': a.body})

    def action_view_revisions(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': _('Revisions'), 'res_model': 'kc.article.revision',
                'views': [(False, 'list'), (False, 'form')], 'domain': [('article_id', '=', self.id)]}

    def action_save_as_template(self):
        self.ensure_one()
        tpl = self.copy({'name': self.name, 'is_template': True, 'state': 'draft', 'author_id': self.env.uid})
        return {'type': 'ir.actions.act_window', 'res_model': 'kc.article', 'res_id': tpl.id, 'views': [(False, 'form')]}

    def action_use_template(self):
        self.ensure_one()
        if not self.is_template:
            raise UserError(_('This article is not a template.'))
        new = self.with_context(active_test=False).copy({'name': self.name, 'is_template': False, 'state': 'draft', 'author_id': self.env.uid})
        return {'type': 'ir.actions.act_window', 'res_model': 'kc.article', 'res_id': new.id, 'views': [(False, 'form')]}
