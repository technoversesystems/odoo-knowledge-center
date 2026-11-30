"""Tag access for partners, tag -> screens, tour groups, contributors, usage count, auto-archive."""
from odoo import api, fields, models


class KcTag(models.Model):
    _inherit = 'kc.tag'

    partner_ids = fields.Many2many('res.partner', 'kc_tag_partner_rel', 'tag_id', 'partner_id', string='Portal access for',
                                   help='Customers and partners (and their contacts) who can read published articles with this tag on the portal.')
    model_ids = fields.Many2many('ir.model', 'kc_tag_model_rel', 'tag_id', 'model_id', string='Show on screens',
                                 help='Articles with this tag are suggested on these screens.')


class KcArticle(models.Model):
    _inherit = 'kc.article'

    contributor_ids = fields.Many2many('res.users', compute='_compute_contributors', string='Contributors')
    contributor_count = fields.Integer(compute='_compute_contributors')
    usage_count = fields.Integer('Used in e-mails', readonly=True, copy=False)
    archive_date = fields.Date('Archive on', help='The article is archived automatically on this date.', copy=False)

    @api.depends('revision_ids', 'author_id')
    def _compute_contributors(self):
        for a in self:
            users = a.author_id | a.sudo().revision_ids.mapped('create_uid')
            a.contributor_ids = users
            a.contributor_count = len(users)

    @api.model
    def _kc_portal_domain(self, user=None):
        user = user or self.env.user
        dom = super()._kc_portal_domain(user)
        if user._is_public():
            return dom
        partners = (user.partner_id | user.partner_id.commercial_partner_id).ids
        mine = [('state', '=', 'published'), ('is_template', '=', False), ('tag_ids.partner_ids', 'in', partners)]
        return ['|'] + ['&'] * (len(dom) - 1) + dom + ['&', '&'] + mine

    @api.model
    def kc_for_model(self, model, limit=6):
        res = super().kc_for_model(model, limit=limit)
        rec = self.env['ir.model'].sudo()._get(model)
        if rec and len(res) < limit:
            seen = [r['id'] for r in res]
            res += self.search([('tag_ids.model_ids', 'in', rec.ids), ('is_template', '=', False), ('id', 'not in', seen)],
                               limit=limit - len(res))._kc_card()
        return res

    @api.model
    def _cron_review(self):
        res = super()._cron_review()
        self.search([('archive_date', '!=', False), ('archive_date', '<=', fields.Date.context_today(self))]).write({'active': False})
        return res


class KcTour(models.Model):
    _inherit = 'kc.tour'

    group_ids = fields.Many2many('res.groups', 'kc_tour_group_rel', 'tour_id', 'group_id', string='Assign to groups',
                                 help='Everyone in these groups takes the tour.')

    @api.depends('user_ids', 'step_ids', 'group_ids')
    def _compute_attendees(self):
        for t in self:
            users = t.user_ids | t.group_ids.sudo().all_user_ids.filtered(lambda u: not u.share)
            t.attendee_ids = [(5,)] + [(0, 0, {'user_id': u.id, 'progress': t._progress_for(u)}) for u in users] if t.id else False

    def action_assign(self):
        for t in self:
            t.user_ids |= t.group_ids.sudo().all_user_ids.filtered(lambda u: not u.share)
        return super().action_assign()


class MailComposer(models.TransientModel):
    _inherit = 'mail.compose.message'

    def action_send_mail(self):
        arts = self.kc_article_ids
        res = super().action_send_mail()
        for a in arts.sudo():
            a.usage_count += 1
        return res
