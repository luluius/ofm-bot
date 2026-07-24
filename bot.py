import os
import discord
from discord.ext import commands
from dotenv import load_dotenv
import sqlite3
import google.generativeai as genai

# Charge les variables d'environnement
load_dotenv()

# Configuration Gemini API
gemini_api_key = os.getenv("GEMINI_API_KEY")
if gemini_api_key:
    genai.configure(api_key=gemini_api_key)
    model = genai.GenerativeModel('gemini-1.5-flash')
else:
    model = None

# Configuration BDD
def init_db():
    conn = sqlite3.connect('comptes.db')
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS accounts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            site TEXT,
            email TEXT,
            password TEXT
        )
    ''')
    conn.commit()
    conn.close()

init_db()

# Configuration des permissions (Intents)
intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix='!', intents=intents)

# --- 1. FONCTIONNALITÉ : PHOTO OFM ---
class PhotoActionView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="modele non DM", style=discord.ButtonStyle.secondary, custom_id="btn_non_dm")
    async def button_non_dm(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.handle_click(interaction, button)

    @discord.ui.button(label="modele DM", style=discord.ButtonStyle.secondary, custom_id="btn_dm")
    async def button_dm(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.handle_click(interaction, button)

    @discord.ui.button(label="modele rediriger sur insta", style=discord.ButtonStyle.secondary, custom_id="btn_insta")
    async def button_insta(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.handle_click(interaction, button)

    async def handle_click(self, interaction: discord.Interaction, clicked_button: discord.ui.Button):
        for child in self.children:
            if isinstance(child, discord.ui.Button):
                child.style = discord.ButtonStyle.secondary
        clicked_button.style = discord.ButtonStyle.success
        nouveau_texte = f"📸 Photo détectée ! (Sélectionné par **{interaction.user.display_name}**)"
        await interaction.response.edit_message(content=nouveau_texte, view=self)


# --- 2. FONCTIONNALITÉ : GESTIONNAIRE DE COMPTES ---

class AccountModal(discord.ui.Modal, title='Enregistrer un nouveau compte'):
    site = discord.ui.TextInput(
        label='Nom du site ou de l\'application',
        placeholder='Ex: Netflix, Instagram...',
        required=True
    )
    email = discord.ui.TextInput(
        label='Email / Identifiant',
        placeholder='Ex: contact@email.com',
        required=True
    )
    password = discord.ui.TextInput(
        label='Mot de passe',
        placeholder='***',
        required=True
    )

    async def on_submit(self, interaction: discord.Interaction):
        conn = sqlite3.connect('comptes.db')
        c = conn.cursor()
        c.execute("INSERT INTO accounts (site, email, password) VALUES (?, ?, ?)",
                  (self.site.value, self.email.value, self.password.value))
        conn.commit()
        conn.close()
        await interaction.response.send_message(f"✅ Compte pour **{self.site.value}** enregistré avec succès !", ephemeral=True, delete_after=3.0)


class DeleteAccountModal(discord.ui.Modal, title='Supprimer un compte'):
    site = discord.ui.TextInput(
        label='Nom exact du site à supprimer',
        placeholder='Ex: Netflix',
        required=True
    )

    async def on_submit(self, interaction: discord.Interaction):
        conn = sqlite3.connect('comptes.db')
        c = conn.cursor()
        c.execute("DELETE FROM accounts WHERE site = ?", (self.site.value,))
        deleted = c.rowcount
        conn.commit()
        conn.close()
        if deleted > 0:
            await interaction.response.send_message(f"🗑️ Compte **{self.site.value}** supprimé avec succès !", ephemeral=True, delete_after=3.0)
        else:
            await interaction.response.send_message(f"⚠️ Aucun compte trouvé pour le nom **{self.site.value}**.", ephemeral=True, delete_after=3.0)


class EditAccountModal(discord.ui.Modal, title='Modifier un compte'):
    site = discord.ui.TextInput(
        label='Nom exact du site à modifier',
        placeholder='Ex: Netflix',
        required=True
    )
    email = discord.ui.TextInput(
        label='Nouvel Email (laissez vide si inchangé)',
        placeholder='Ex: nouveau@email.com',
        required=False
    )
    password = discord.ui.TextInput(
        label='Nouveau MDP (laissez vide si inchangé)',
        placeholder='***',
        required=False
    )

    async def on_submit(self, interaction: discord.Interaction):
        conn = sqlite3.connect('comptes.db')
        c = conn.cursor()
        
        updates = []
        params = []
        if self.email.value.strip():
            updates.append("email = ?")
            params.append(self.email.value.strip())
        if self.password.value.strip():
            updates.append("password = ?")
            params.append(self.password.value.strip())
            
        if not updates:
            await interaction.response.send_message("⚠️ Vous n'avez rien modifié.", ephemeral=True, delete_after=3.0)
            return

        query = f"UPDATE accounts SET {', '.join(updates)} WHERE site = ?"
        params.append(self.site.value)
        
        c.execute(query, tuple(params))
        updated = c.rowcount
        conn.commit()
        conn.close()
        
        if updated > 0:
            await interaction.response.send_message(f"✏️ Compte **{self.site.value}** modifié avec succès !", ephemeral=True, delete_after=3.0)
        else:
            await interaction.response.send_message(f"⚠️ Aucun compte trouvé pour le nom **{self.site.value}**.", ephemeral=True, delete_after=3.0)


class AccountSetupView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="➕ Enregistrer", style=discord.ButtonStyle.primary, custom_id="btn_add_account")
    async def button_add_account(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(AccountModal())

    @discord.ui.button(label="✏️ Modifier", style=discord.ButtonStyle.secondary, custom_id="btn_edit_account")
    async def button_edit_account(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(EditAccountModal())

    @discord.ui.button(label="❌ Supprimer", style=discord.ButtonStyle.danger, custom_id="btn_del_account")
    async def button_del_account(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(DeleteAccountModal())

@bot.command()
async def setup_passwords(ctx):
    # On autorise la commande uniquement dans le salon demandé (1530314388056313936)
    if ctx.channel.id != 1530314388056313936:
        return
    await ctx.send("🔑 **Gestionnaire de comptes**\nUtilisez les boutons ci-dessous pour gérer vos mots de passe.", view=AccountSetupView())
    try:
        await ctx.message.delete()
    except:
        pass


# --- 3. FONCTIONNALITÉ : ASSISTANT IA ---

class DeleteMessageView(discord.ui.View):
    def __init__(self, original_message_id: int = None):
        super().__init__(timeout=None)
        self.original_message_id = original_message_id

    @discord.ui.button(label="🗑️ Supprimer l'historique", style=discord.ButtonStyle.danger, custom_id="btn_delete_ai")
    async def button_delete(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message("🗑️", ephemeral=True, delete_after=1)

        # --- Suppression du message original de l'utilisateur ---
        # On récupère l'ID du message d'origine via la référence Discord (reply)
        original_id = None
        if interaction.message.reference:
            original_id = interaction.message.reference.message_id
        if not original_id:
            original_id = self.original_message_id

        print(f"[DEBUG] Message bot ID: {interaction.message.id}")
        print(f"[DEBUG] Message reference: {interaction.message.reference}")
        print(f"[DEBUG] Original ID à supprimer: {original_id}")
        print(f"[DEBUG] Permissions bot: {interaction.channel.permissions_for(interaction.guild.me)}")

        if original_id:
            try:
                original_msg = await interaction.channel.fetch_message(original_id)
                await original_msg.delete()
                print("[DEBUG] ✅ Message original supprimé")
            except discord.Forbidden:
                print("[DEBUG] ❌ ERREUR PERMISSION : le bot ne peut pas supprimer ce message")
            except discord.NotFound:
                print("[DEBUG] ⚠️ Message original introuvable (déjà supprimé ?)")
            except Exception as e:
                print(f"[DEBUG] ❌ Erreur inattendue: {e}")
        else:
            print("[DEBUG] ❌ Pas d'ID original trouvé")

        # --- Suppression de la réponse du bot ---
        try:
            await interaction.message.delete()
            print("[DEBUG] ✅ Message bot supprimé")
        except Exception as e:
            print(f"[DEBUG] ❌ Erreur suppression bot: {e}")

@bot.command()
async def ia(ctx, *, question: str):
    if model:
        async with ctx.typing():
            conn = sqlite3.connect('comptes.db')
            c = conn.cursor()
            c.execute("SELECT site, email, password FROM accounts")
            accounts = c.fetchall()
            conn.close()

            accounts_text = "\n".join([f"Site: {acc[0]}, Email: {acc[1]}, Mdp: {acc[2]}" for acc in accounts])
            prompt = f"Voici les comptes dans la base de données :\n{accounts_text}\n\nL'utilisateur demande : {question}\n\nRéponds de manière précise."

            try:
                response = model.generate_content(prompt)
                await ctx.reply(response.text, view=DeleteMessageView())
            except Exception as e:
                await ctx.reply(f"❌ Erreur avec l'API Gemini : vérifiez votre clé API.", view=DeleteMessageView())
    else:
        await ctx.reply("⚠️ L'API Gemini n'est pas configurée.", view=DeleteMessageView())


@bot.event
async def on_ready():
    bot.add_view(PhotoActionView())
    bot.add_view(AccountSetupView())
    bot.add_view(DeleteMessageView())
    print(f'✅ Bot connecté en tant que {bot.user}')

@bot.event
async def on_message(message: discord.Message):
    if message.author == bot.user:
        return

    # A. Salon des photos OFM (ID: 1530307640024891524)
    if message.channel.id == 1530307640024891524:
        has_photo = False
        for attachment in message.attachments:
            if attachment.content_type and attachment.content_type.startswith('image/'):
                has_photo = True
                break
        
        if has_photo:
            view = PhotoActionView()
            await message.reply("📸 Photo détectée ! Veuillez sélectionner une catégorie :", view=view)

    # B. Assistant de recherche de comptes (déclenché par "bos" ou "boss")
    msg_lower = message.content.lower()
    mots = msg_lower.split()
    if "bos" in mots or "boss" in mots or msg_lower.startswith("bos") or msg_lower.startswith("boss"):
        async with message.channel.typing():
            conn = sqlite3.connect('comptes.db')
            c = conn.cursor()
            c.execute("SELECT site, email, password FROM accounts")
            accounts = c.fetchall()
            conn.close()

            # Recherche simple : si le nom d'un site enregistré est dans le message
            reponse = ""
            trouve = False
            for site, email, mdp in accounts:
                if site.lower() in msg_lower:
                    reponse += f"📍 **{site}**\n📧 Email : `{email}`\n🔑 MDP : `{mdp}`\n\n"
                    trouve = True
            
            if trouve:
                await message.reply(f"Voici ce que j'ai trouvé boss :\n\n{reponse}", view=DeleteMessageView(original_message_id=message.id))
            else:
                await message.reply("Désolé boss, je n'ai trouvé aucun compte correspondant dans la base de données.", view=DeleteMessageView(original_message_id=message.id))

    await bot.process_commands(message)

if __name__ == "__main__":
    token = os.getenv("DISCORD_TOKEN")
    if not token or token == "VOTRE_TOKEN_ICI":
        print("❌ Erreur : Veuillez configurer votre DISCORD_TOKEN")
    else:
        bot.run(token)
