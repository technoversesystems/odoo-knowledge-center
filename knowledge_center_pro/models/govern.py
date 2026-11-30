"""Governance: section access groups, custom fields per type, review dates and statistics."""
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models


class KcSection(models.Model):
    _inherit = 'kc.section'

    group_ids = fields.Many2many('res.groups', 'kc_section_group_rel', 'section_id', 'group_id', string='Restrict to groups',
                                 help='Only readers in these groups see articles of this section and its sub-sections. Empty = everyone.')
    allowed_group_ids = fields.Many2many('res.groups', 'kc_section_allowed_group_rel', 'section_id', 'group_id',
                                         compute='_compute_allowed_groups', store=True, recursive=True)

    @api.depends('group_ids', 'parent_id.allowed_group_ids')
    def _compute_allowed_groups(self):
        for s in self:
            s.allowed_group_ids = s.group_ids or s.parent_id.allowed_group_ids


class KcType(models.Model):
    _inherit = 'kc.type'

    properties_definition = fields.PropertiesDefinition('Custom fields')


class KcArticle(models.Model):
    _inherit = 'kc.article'

    properties = fields.Properties('Custom fields', definition='type_id.properties_definition', copy=True)
    review_months = fields.Integer('Review every (months)', help='0 = never. A review task is created when the date is reached.')
    reviewer_id = fields.Many2one('res.users', 'Reviewer', default=lambda s: s.env.user, domain=[('share', '=', False)])
    next_review_date = fields.Date(tracking=True)
    review_due = fields.Boolean(compute='_compute_review_due', search='_search_review_due')

    def _compute_review_due(self):
        today = fields.Date.context_today(self)
        for a in self:
            a.review_due = bool(a.next_review_date and a.next_review_date <= today)

    def _search_review_due(self, operator, value):
        today = fields.Date.context_today(self)
        positive = (operator == '=' and value) or (operator == '!=' and not value) or (operator == 'in' and True in value) \
            or (operator == 'not in' and True not in value)
        return [('next_review_date', '<=', today)] if positive else ['|', ('next_review_date', '=', False), ('next_review_date', '>', today)]

    @api.onchange('review_months')
    def _onchange_review_months(self):
        for a in self:
            a.next_review_date = fields.Date.context_today(a) + relativedelta(months=a.review_months) if a.review_months else False

    def _review_activities(self):
        return self.activity_ids.filtered(lambda x: x.summary == 'Review this article')

    def action_mark_reviewed(self):
        today = fields.Date.context_today(self)
        for a in self:
            a.next_review_date = today + relativedelta(months=a.review_months) if a.review_months else False
            a._review_activities().action_feedback('Reviewed')
        return True

    @api.model
    def _cron_review(self):
        todo = self.env.ref('mail.mail_activity_data_todo', raise_if_not_found=False)
        for a in self.search([('review_due', '=', True), ('state', '=', 'published')]):
            if not a._review_activities():
                a.with_context(mail_activity_quick_update=True).activity_schedule(activity_type_id=todo.id if todo else False, summary='Review this article',
                                    user_id=(a.reviewer_id or a.author_id or self.env.user).id, date_deadline=a.next_review_date)
