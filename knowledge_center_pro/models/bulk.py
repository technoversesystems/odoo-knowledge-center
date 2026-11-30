"""Bulk update of many articles at once, and printing articles of a section as one PDF."""
from odoo import _, api, fields, models
from odoo.exceptions import UserError


class KcArticleBulk(models.TransientModel):
    _name = 'kc.article.bulk'
    _description = 'Update Knowledge Articles'

    article_ids = fields.Many2many('kc.article', string='Articles', default=lambda self: self.env.context.get('active_ids'))
    section_id = fields.Many2one('kc.section', 'Move to section')
    type_id = fields.Many2one('kc.type', 'Set type')
    add_tag_ids = fields.Many2many('kc.tag', 'kc_bulk_add_tag_rel', string='Add tags')
    remove_tag_ids = fields.Many2many('kc.tag', 'kc_bulk_remove_tag_rel', string='Remove tags')
    publish = fields.Selection([('keep', 'Keep as is'), ('publish', 'Publish'), ('draft', 'Back to draft')], default='keep', required=True)
    follow = fields.Selection([('keep', 'Keep as is'), ('follow', 'Follow'), ('unfollow', 'Unfollow')], default='keep', required=True)
    favorite = fields.Selection([('keep', 'Keep as is'), ('add', 'Add to my favorites'), ('remove', 'Remove from my favorites')], default='keep', required=True)
    archive = fields.Boolean('Archive')

    def action_apply(self):
        self.ensure_one()
        arts = self.article_ids
        if not arts:
            raise UserError(_('Select at least one article.'))
        vals = {}
        if self.section_id:
            vals['section_id'] = self.section_id.id
        if self.type_id:
            vals['type_id'] = self.type_id.id
        cmds = [(4, t.id) for t in self.add_tag_ids] + [(3, t.id) for t in self.remove_tag_ids]
        if cmds:
            vals['tag_ids'] = cmds
        if self.archive:
            vals['active'] = False
        if vals:
            arts.write(vals)
        if self.publish == 'publish':
            arts.filtered(lambda a: a.state != 'published').action_publish()
        elif self.publish == 'draft':
            arts.action_unpublish()
        if self.follow == 'follow':
            arts.message_subscribe(partner_ids=self.env.user.partner_id.ids)
        elif self.follow == 'unfollow':
            arts.message_unsubscribe(partner_ids=self.env.user.partner_id.ids)
        if self.favorite != 'keep':
            arts.write({'is_favorite': self.favorite == 'add'})
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'message': _('%s articles updated.', len(arts)), 'type': 'success', 'next': {'type': 'ir.actions.act_window_close'}}}


class KcSection(models.Model):
    _inherit = 'kc.section'

    def action_print_articles(self):
        arts = self.env['kc.article'].search([('section_id', 'child_of', self.ids), ('is_template', '=', False)])
        if not arts:
            raise UserError(_('There are no articles in this section.'))
        return self.env.ref('knowledge_center_pro.kc_article_report').report_action(arts)
