"""Knowledge articles: draft -> published, author, section, tags, type, views and likes."""
import html
import re

from odoo import api, fields, models

BLOCK = re.compile(r"</?(p|div|br|li|ul|ol|h\d|tr|td|th|table|blockquote|pre)[^>]*>", re.I)


class KcArticle(models.Model):
    _name = 'kc.article'
    _description = 'Knowledge Article'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'sequence, write_date desc, id desc'

    name = fields.Char('Title', required=True, tracking=True, translate=True)
    body = fields.Html(translate=True, sanitize_style=True)
    summary = fields.Text(compute='_compute_summary', store=True)
    section_id = fields.Many2one('kc.section', index=True, tracking=True)
    tag_ids = fields.Many2many('kc.tag', string='Tags')
    type_id = fields.Many2one('kc.type', 'Type')
    author_id = fields.Many2one('res.users', default=lambda self: self.env.user, tracking=True)
    state = fields.Selection([('draft', 'Draft'), ('published', 'Published')], default='draft', required=True, tracking=True, index=True)
    published_date = fields.Datetime(readonly=True, copy=False)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True, tracking=True)
    color = fields.Integer()
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)
    views_count = fields.Integer('Views', readonly=True, copy=False)
    like_user_ids = fields.Many2many('res.users', 'kc_article_like_rel', 'article_id', 'user_id', copy=False)
    dislike_user_ids = fields.Many2many('res.users', 'kc_article_dislike_rel', 'article_id', 'user_id', copy=False)
    likes_count = fields.Integer('Likes', compute='_compute_likes', store=True)
    dislikes_count = fields.Integer('Dislikes', compute='_compute_likes', store=True)
    liked = fields.Boolean(compute='_compute_my_vote')
    disliked = fields.Boolean(compute='_compute_my_vote')

    @api.depends('body')
    def _compute_summary(self):
        for a in self:
            text = ' '.join(html.unescape(re.sub(r'<[^>]+>', '', BLOCK.sub(' ', a.body or ''))).split())
            a.summary = text[:280] + ('...' if len(text) > 280 else '')

    @api.depends('like_user_ids', 'dislike_user_ids')
    def _compute_likes(self):
        for a in self:
            a.likes_count, a.dislikes_count = len(a.like_user_ids), len(a.dislike_user_ids)

    @api.depends_context('uid')
    @api.depends('like_user_ids', 'dislike_user_ids')
    def _compute_my_vote(self):
        for a in self:
            a.liked = self.env.user in a.like_user_ids
            a.disliked = self.env.user in a.dislike_user_ids

    def action_publish(self):
        self.write({'state': 'published', 'published_date': fields.Datetime.now()})

    def action_unpublish(self):
        self.write({'state': 'draft'})

    def _vote(self, like):
        me = self.env.user
        for a in self.sudo():
            mine, other = ('like_user_ids', 'dislike_user_ids') if like else ('dislike_user_ids', 'like_user_ids')
            a.write({mine: [(3 if me in a[mine] else 4, me.id)], other: [(3, me.id)]})

    def action_like(self):
        self._vote(True)

    def action_dislike(self):
        self._vote(False)

    def action_register_view(self):
        """Called when an article is opened: one more view (sudo, readers cannot write)."""
        for a in self.sudo():
            a.views_count += 1
        return True
