import io
import json
from datetime import datetime, timezone

import discord
from discord import app_commands
import database

class ForgetMeView(discord.ui.View):
    def __init__(self, user_id: str):
        super().__init__(timeout=60)
        self.user_id = user_id

    @discord.ui.button(label="Yes", style=discord.ButtonStyle.danger)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        counts = await database.delete_all_user_data(self.user_id)
        for item in self.children:
            item.disabled = True
        # edit_message (not message.edit) because this is an ephemeral message
        await interaction.response.edit_message(
            content=(f"Your data has been deleted "
                     f"({counts['entries']} entries, {counts['budgets']} budgets)."),
            embed=None, view=self
        )
        self.stop()

    @discord.ui.button(label="Cancel", style=discord.ButtonStyle.secondary)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        for item in self.children:
            item.disabled = True
        await interaction.response.edit_message(content="Cancelled.", embed=None, view=self)
        self.stop()

@app_commands.command(name="forgetme", description="Permanently delete all your WalletTracker data")
async def forgetme(interaction: discord.Interaction):
    await interaction.response.send_message(
        "⚠️ This permanently deletes all your spending entries, budgets, summary "
        "settings and timezone across every server and cannot be undone.\n"
        "Copies in rotating backups are removed as backups expire.",
        view=ForgetMeView(str(interaction.user.id)),
        ephemeral=True
    )

@app_commands.command(name="exportdata", description="Download a copy of all your WalletTracker data")
async def exportdata(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)
    data = await database.get_all_user_data(str(interaction.user.id))

    if not any(data.values()):
        await interaction.followup.send("You have no data stored.", ephemeral=True)
        return

    payload = {"exported_at": datetime.now(timezone.utc).isoformat(), "data": data}
    buf = io.BytesIO(json.dumps(payload, indent=2).encode("utf-8"))
    await interaction.followup.send(
        "Here's everything WalletTracker has stored about you:",
        file=discord.File(buf, filename="wallettracker_export.json"),
        ephemeral=True
    )