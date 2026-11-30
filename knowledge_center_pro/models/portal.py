"""Website / portal knowledge base: visibility per article and secret share links."""
from odoo import api, fields, models


class KcArticle(models.Model):
    _name = 'kc.article'
    _inherit = ['kc.article', 'portal.mixin']

    visibility = fields.Selection([('internal', 'Internal users'), ('portal', 'Portal users (customers, partners)'), ('public', 'Everyone (website)')],
                                  default='internal', required=True, tracking=True,
                                  help='Who can read the published article on /knowledge. Share links work for any article.')
    share_url = fields.Char('Share link', compute='_compute_share_url')

    def _compute_access_url(self):
        super()._compute_access_url()
        for a in self:
            a.access_url = '/knowledge/%s' % a.id

    def _compute_share_url(self):
        base = self.get_base_url()
        for a in self:
            a.share_url = base + a.get_portal_url() if a.id and a.access_token else False

    def action_create_share_link(self):
        self._portal_ensure_token()
        return True

    def action_reset_share_link(self):
        self.write({'access_token': False})
        return True

    @api.model
    def _kc_portal_domain(self, user=None):
        user = user or self.env.user
        levels = ['public'] if user._is_public() else ['public', 'portal'] + (['internal'] if not user.share else [])
        return [('state', '=', 'published'), ('is_template', '=', False), ('visibility', 'in', levels)]
