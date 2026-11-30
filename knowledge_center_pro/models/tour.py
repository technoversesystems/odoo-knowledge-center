"""Learning tours: ordered articles to read, with read confirmations and progress per person."""
from odoo import api, fields, models


class KcArticleRead(models.Model):
    _name = 'kc.article.read'
    _description = 'Article Read Confirmation'
    _order = 'date desc'

    article_id = fields.Many2one('kc.article', required=True, ondelete='cascade', index=True)
    user_id = fields.Many2one('res.users', required=True, default=lambda s: s.env.user, ondelete='cascade', index=True)
    date = fields.Datetime(default=fields.Datetime.now, required=True)

    _sql_constraints = [('uniq', 'unique(article_id, user_id)', 'Already confirmed.')]


class KcArticle(models.Model):
    _inherit = 'kc.article'

    read_ids = fields.One2many('kc.article.read', 'article_id', 'Read confirmations')
    read_count = fields.Integer(compute='_compute_read')
    is_read = fields.Boolean('Read by me', compute='_compute_read')

    @api.depends_context('uid')
    def _compute_read(self):
        R = self.env['kc.article.read'].sudo()
        for a in self:
            reads = R.search([('article_id', '=', a.id)]) if a.id else R
            a.read_count = len(reads)
            a.is_read = self.env.uid in reads.user_id.ids

    def action_confirm_read(self):
        R = self.env['kc.article.read'].sudo()
        for a in self:
            if not R.search_count([('article_id', '=', a.id), ('user_id', '=', self.env.uid)]):
                R.create({'article_id': a.id, 'user_id': self.env.uid})
        self.invalidate_model(['read_count', 'is_read'])
        self.env['kc.tour'].invalidate_model(['my_progress', 'attendee_ids'])
        tour = self.env['kc.tour'].browse(self.env.context.get('kc_tour_id')).exists()
        return tour.action_continue() if tour else True

    def action_view_reads(self):
        return {'type': 'ir.actions.act_window', 'name': 'Read confirmations', 'res_model': 'kc.article.read',
                'view_mode': 'tree', 'domain': [('article_id', '=', self.id)]}


class KcTour(models.Model):
    _name = 'kc.tour'
    _description = 'Learning Tour'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'sequence, name'

    name = fields.Char(required=True, tracking=True)
    sequence = fields.Integer(default=10)
    description = fields.Text()
    active = fields.Boolean(default=True)
    company_id = fields.Many2one('res.company', default=lambda s: s.env.company)
    step_ids = fields.One2many('kc.tour.step', 'tour_id', 'Steps', copy=True)
    step_count = fields.Integer(compute='_compute_progress')
    user_ids = fields.Many2many('res.users', string='Assigned to', domain=[('share', '=', False)])
    my_progress = fields.Float('My progress', compute='_compute_progress')
    attendee_ids = fields.One2many('kc.tour.attendee', 'tour_id', compute='_compute_attendees')

    def _progress_for(self, user):
        arts = self.step_ids.article_id
        if not arts:
            return 0.0
        done = self.env['kc.article.read'].sudo().search_count([('article_id', 'in', arts.ids), ('user_id', '=', user.id)])
        return round(100.0 * done / len(arts), 1)

    @api.depends('step_ids.article_id')
    @api.depends_context('uid')
    def _compute_progress(self):
        for t in self:
            t.step_count = len(t.step_ids)
            t.my_progress = t._progress_for(self.env.user)

    @api.depends('user_ids', 'step_ids')
    def _compute_attendees(self):
        A = self.env['kc.tour.attendee']
        for t in self:
            t.attendee_ids = [(5,)] + [(0, 0, {'user_id': u.id, 'progress': t._progress_for(u)}) for u in t.user_ids] if t.id else A

    def action_continue(self):
        self.ensure_one()
        R = self.env['kc.article.read'].sudo()
        for step in self.step_ids.sorted('sequence'):
            if not R.search_count([('article_id', '=', step.article_id.id), ('user_id', '=', self.env.uid)]):
                return {'type': 'ir.actions.act_window', 'res_model': 'kc.article', 'res_id': step.article_id.id,
                        'view_mode': 'form', 'target': 'current', 'context': {'kc_tour_id': self.id},
                        'name': '%s (%s/%s)' % (self.name, list(self.step_ids.sorted('sequence')).index(step) + 1, len(self.step_ids))}
        return {'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'title': self.name, 'message': 'Tour completed. Well done!', 'type': 'success',
                           'next': {'type': 'ir.actions.act_window_close'}}}

    def action_assign(self):
        todo = self.env.ref('mail.mail_activity_data_todo', raise_if_not_found=False)
        for t in self:
            for u in t.user_ids:
                if t._progress_for(u) < 100 and not t.activity_ids.filtered(lambda a: a.user_id == u):
                    t.with_context(mail_activity_quick_update=True).activity_schedule(activity_type_id=todo.id if todo else False, summary='Complete the tour: %s' % t.name, user_id=u.id)
        return True


class KcTourStep(models.Model):
    _name = 'kc.tour.step'
    _description = 'Tour Step'
    _order = 'sequence, id'

    tour_id = fields.Many2one('kc.tour', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(default=10)
    article_id = fields.Many2one('kc.article', required=True, ondelete='cascade', domain=[('is_template', '=', False)])


class KcTourAttendee(models.TransientModel):
    _name = 'kc.tour.attendee'
    _description = 'Tour Progress'

    tour_id = fields.Many2one('kc.tour')
    user_id = fields.Many2one('res.users', 'Person')
    progress = fields.Float()
