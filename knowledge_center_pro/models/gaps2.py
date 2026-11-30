"""Selection basket kept across searches, print by tag, articles inside activities."""
from markupsafe import Markup

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class KcArticle(models.Model):
    _inherit = 'kc.article'

    selected_user_ids = fields.Many2many('res.users', 'kc_article_selected_rel', 'article_id', 'user_id', copy=False)
    is_selected = fields.Boolean('In my selection', compute='_compute_is_selected', search='_search_is_selected')

    @api.depends_context('uid')
    def _compute_is_selected(self):
        for a in self:
            a.is_selected = self.env.user in a.sudo().selected_user_ids

    def _search_is_selected(self, operator, value):
        positive = (operator == '=' and value) or (operator == '!=' and not value) or (operator == 'in' and True in value) \
            or (operator == 'not in' and True not in value)
        return [('selected_user_ids', 'in' if positive else 'not in', [self.env.uid])]

    def action_select(self):
        self.sudo().write({'selected_user_ids': [(4, self.env.uid)]})
        self._kc_drop_cache()
        return True

    def _kc_drop_cache(self):
        (self.invalidate_model if hasattr(self, 'invalidate_model') else self.invalidate_cache)(['is_selected'])

    def action_unselect(self):
        self.sudo().write({'selected_user_ids': [(3, self.env.uid)]})
        self._kc_drop_cache()
        return True

    @api.model
    def action_clear_selection(self):
        self.search([('is_selected', '=', True)]).action_unselect()
        return {'type': 'ir.actions.client', 'tag': 'reload'}


class KcTag(models.Model):
    _inherit = 'kc.tag'

    def action_print_articles(self):
        arts = self.env['kc.article'].search([('tag_ids', 'child_of', self.ids), ('is_template', '=', False), ('state', '=', 'published')])
        if not arts:
            raise UserError(_('There are no published articles with this tag.'))
        return self.env.ref('knowledge_center_pro.kc_article_report').report_action(arts)


class MailActivity(models.Model):
    _inherit = 'mail.activity'

    kc_article_ids = fields.Many2many('kc.article', 'kc_activity_article_rel', 'activity_id', 'article_id', string='Knowledge',
                                      domain=[('is_template', '=', False)])

    @api.onchange('kc_article_ids')
    def _onchange_kc_articles(self):
        links = Markup('').join(Markup('<li><a href="%s">%s</a></li>') % (a.get_base_url() + '/knowledge/%s' % a._origin.id, a.name)
                                for a in self.kc_article_ids if a._origin.id)
        if links:
            note = self.note or Markup('')
            marker = Markup('<ul data-kc-activity="1">')
            if marker in note:
                note = note[:note.index(marker)]
            self.note = Markup(note) + marker + links + Markup('</ul>')
