import asyncio
import uuid
from sentence_transformers import SentenceTransformer
from qdrant_client import AsyncQdrantClient
from qdrant_client.models import VectorParams, Distance

from core.config import settings
from core.database import engine, Base, AsyncSessionLocal
from models.database_models import KnowledgeSource, KnowledgeDomain
from ingestion.quran_etl import QuranIndexer, QuranVerseInputSchema
from ingestion.tafsir_etl import TafsirIndexer, TafsirEntryInputSchema


async def seed_database():
    print("[SEED] Starting database initialization and seeding process...")

    # 1. Initialize Relational Database Schema
    print("[SEED] Connecting to PostgreSQL and creating tables...")
    async with engine.begin() as conn:
        # Drop tables first to ensure clean seed
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    print("[SEED] PostgreSQL tables created successfully.")

    # 2. Initialize Qdrant Vector Collection
    print(f"[SEED] Connecting to Qdrant at {settings.QDRANT_HOST}:{settings.QDRANT_PORT}...")
    qdrant_client = AsyncQdrantClient(
        host=settings.QDRANT_HOST,
        port=settings.QDRANT_PORT,
        api_key=settings.QDRANT_API_KEY,
        url=settings.QDRANT_URL,
    )
    
    collection_name = "quran_semantic"
    print(f"[SEED] Recreating Qdrant collection '{collection_name}' (1024 dimensions, Cosine distance)...")
    await qdrant_client.recreate_collection(
        collection_name=collection_name,
        vectors_config=VectorParams(
            size=1024,  # BAAI/bge-m3 uses 1024 dimensions
            distance=Distance.COSINE,
        ),
    )
    print("[SEED] Qdrant collection recreated successfully.")

    # 3. Load Embedding Model
    print(f"[SEED] Loading SentenceTransformer model '{settings.EMBEDDING_MODEL_NAME}'...")
    embedding_model = SentenceTransformer(settings.EMBEDDING_MODEL_NAME)
    print("[SEED] Model loaded successfully.")

    # 4. Prepare Sample Quran Data
    sample_verses = [
        # Surah Al-Fatihah (1)
        {
            "surah_id": 1,
            "ayah_id": 1,
            "text_ar": "بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ",
            "text_en": "In the name of Allah, the Entirely Merciful, the Especially Merciful.",
        },
        {
            "surah_id": 1,
            "ayah_id": 2,
            "text_ar": "الْحَمْدُ لِلَّهِ رَبِّ الْعَالَمِينَ",
            "text_en": "All praise is due to Allah, Lord of the worlds.",
        },
        {
            "surah_id": 1,
            "ayah_id": 3,
            "text_ar": "الرَّحْمَٰنِ الرَّحِيمِ",
            "text_en": "The Entirely Merciful, the Especially Merciful.",
        },
        {
            "surah_id": 1,
            "ayah_id": 4,
            "text_ar": "مَالِكِ يَوْمِ الدِّينِ",
            "text_en": "Sovereign of the Day of Recompense.",
        },
        {
            "surah_id": 1,
            "ayah_id": 5,
            "text_ar": "إِيَّاكَ نَعْبُدُ وَإِيَّاكَ نَسْتَعِينُ",
            "text_en": "It is You we worship and You we ask for help.",
        },
        {
            "surah_id": 1,
            "ayah_id": 6,
            "text_ar": "اهْدِنَا الصِّرَاطَ الْمُسْتَقِيمَ",
            "text_en": "Guide us to the straight path.",
        },
        {
            "surah_id": 1,
            "ayah_id": 7,
            "text_ar": "صِرَاطَ الَّذِينَ أَنْعَمْتَ عَلَيْهِمْ غَيْرِ الْمَغْضُوبِ عَلَيْهِمْ وَلَا الضَّالِّينَ",
            "text_en": "The path of those upon whom You have bestowed favor, not of those who have earned [Your] anger or of those who are astray.",
        },
        # Surah Al-Baqarah (2) Ayatul Kursi (255)
        {
            "surah_id": 2,
            "ayah_id": 255,
            "text_ar": "اللَّهُ لَا إِلَٰهَ إِلَّا هُوَ الْحَيُّ الْقَيُّومُ ۚ لَا تَأْخُذُهُ سِنَةٌ وَلَا نَوْمٌ ۚ لَّهُ مَا فِي السَّمَاوَاتِ وَمَا فِي الْأَرْضِ ۗ مَن ذَا الَّذِي يَشْفَعُ عِندَهُ إِلَّا بِإِذْنِهِ ۚ يَعْلَمُ مَا بَيْنَ أَيْدِيهِمْ وَمَا خَلْفَهُمْ ۖ وَلَا يُحِيطُونَ بِشَيْءٍ مِّنْ عِلْمِهِ إِلَّا بِمَا شَاءَ ۚ وَسِعَ كُرْسِيُّهُ السَّمَاوَاتِ وَالْأَرْضَ ۖ وَلَا يَئُودُهُ حِفْظُهُمَا ۚ وَهُوَ الْعَلِيُّ الْعَظِيمُ",
            "text_en": "Allah - there is no deity except Him, the Ever-Living, the Sustainer of all existence. Neither drowsiness overtakes Him nor sleep. To Him belongs whatever is in the heavens and whatever is on the earth. Who is it that can intercede with Him except by His permission? He knows what is before them and what is behind them, and they encompass not a thing of His knowledge except for what He wills. His Kursi extends over the heavens and the earth, and their preservation tires Him not. And He is the Most High, the Most Great.",
        },
        # Surah Al-Asr (103)
        {
            "surah_id": 103,
            "ayah_id": 1,
            "text_ar": "وَالْعَصْرِ",
            "text_en": "By time,",
        },
        {
            "surah_id": 103,
            "ayah_id": 2,
            "text_ar": "إِنَّ الْإِنسَانَ لَفِي خُسْرٍ",
            "text_en": "Indeed, mankind is in loss,",
        },
        {
            "surah_id": 103,
            "ayah_id": 3,
            "text_ar": "إِلَّا الَّذِينَ آمَنُوا وَعَمِلُوا الصَّالِحَاتِ وَتَوَاصَوْا بِالْحَقِّ وَتَوَاصَوْا بِالصَّبْرِ",
            "text_en": "Except for those who have believed and done righteous deeds and advised each other to truth and advised each other to patience.",
        },
        # Surah Al-Kawthar (108)
        {
            "surah_id": 108,
            "ayah_id": 1,
            "text_ar": "إِنَّا أَعْطَيْنَاكَ الْكَوْثَرَ",
            "text_en": "Indeed, We have granted you, [O Muhammad], Al-Kawthar.",
        },
        {
            "surah_id": 108,
            "ayah_id": 2,
            "text_ar": "فَصَلِّ لِرَبِّكَ وَانْحَرْ",
            "text_en": "So pray to your Lord and sacrifice [to Him alone].",
        },
        {
            "surah_id": 108,
            "ayah_id": 3,
            "text_ar": "إِنَّ شَانِئَكَ هُوَ الْأَبْتَرُ",
            "text_en": "Indeed, your enemy is the one cut off.",
        }
    ]

    print("[SEED] Transforming and indexing Quran verses...")
    quran_indexer = QuranIndexer(embedding_model)
    raw_quran_data = [QuranVerseInputSchema(**v) for v in sample_verses]
    quran_chunks = await quran_indexer.transform_and_chunk([v.model_dump() for v in raw_quran_data])

    # Open DB session and execute Quran ingestion
    async with AsyncSessionLocal() as session:
        await quran_indexer.embed_and_load(
            chunks=quran_chunks,
            qdrant_client=qdrant_client,
            db_session=session,
            collection_name=collection_name,
        )

    # 5. Prepare and Seed Tafsirs
    # Let's seed two Tafsir sources
    source_english_id = uuid.uuid4()
    source_malayalam_id = uuid.uuid4()

    async with AsyncSessionLocal() as session:
        async with session.begin():
            # Add Knowledge Sources
            source_english = KnowledgeSource(
                id=source_english_id,
                title="Hilali & Muhsin Khan",
                domain=KnowledgeDomain.TAFSIR,
                language="en"
            )
            source_malayalam = KnowledgeSource(
                id=source_malayalam_id,
                title="Malayalam Tafsir (Parappoor)",
                domain=KnowledgeDomain.TAFSIR,
                language="ml"
            )
            session.add(source_english)
            session.add(source_malayalam)
        print("[SEED] Knowledge Sources inserted into PostgreSQL.")

    # Tafsir entry texts
    sample_tafsirs_english = [
        {
            "verse_id": "1:1",
            "text": "In the name of Allah... According to Hilali & Muhsin Khan, this opening signifies starting with all the names of Allah, who is the Sole Deity worthy of worship, the Most Gracious, the Most Merciful."
        },
        {
            "verse_id": "1:2",
            "text": "Praise be to Allah, the Lord of Al-'Alamin (mankind, jinn and all that exists)."
        },
        {
            "verse_id": "1:3",
            "text": "The Most Gracious, the Most Merciful."
        },
        {
            "verse_id": "1:4",
            "text": "The Sole Owner (and the Only Ruling Judge) of the Day of Recompense."
        },
        {
            "verse_id": "1:5",
            "text": "You (Alone) we worship, and You (Alone) we ask for help (for each and everything)."
        },
        {
            "verse_id": "1:6",
            "text": "Guide us to the Straight Way."
        },
        {
            "verse_id": "1:7",
            "text": "The Way of those on whom You have bestowed Your Grace, not (the way) of those who earned Your Anger, nor of those who went astray."
        },
        {
            "verse_id": "2:255",
            "text": "Known as Ayat-al-Kursi (the Verse of the Footstool). It describes Allah's unique attributes: His absolute existence, Ever-Living nature (Al-Hayy), self-sufficiency (Al-Qayyum), all-encompassing knowledge, and supreme authority."
        },
        {
            "verse_id": "103:1",
            "text": "By Al-'Asr (the time). Allah swears by time, denoting its importance as the period in which human actions, both good and bad, occur."
        },
        {
            "verse_id": "103:2",
            "text": "Verily, man is in loss. Every human being is walking towards destruction and ultimate loss in this world and the hereafter, unless they possess specific characteristics."
        },
        {
            "verse_id": "103:3",
            "text": "Except those who believe, do righteous deeds, and advise one another to truth and patience. Salvation belongs solely to those who hold correct faith, practice good, and mutual-counsel each other in patience."
        },
        {
            "verse_id": "108:1",
            "text": "Indeed, We have granted you [O Muhammad] Al-Kawthar (a river in Paradise, or abundant goodness)."
        },
        {
            "verse_id": "108:2",
            "text": "Therefore turn in prayer to your Lord and sacrifice (to Him alone)."
        },
        {
            "verse_id": "108:3",
            "text": "For he who hates you [O Muhammad], he will be cut off (from all good in this world and the Next)."
        }
    ]

    sample_tafsirs_malayalam = [
        {
            "verse_id": "1:1",
            "text": "പരമകാരുണികനും കരുണാനിധിയുമായ അല്ലാഹുവിന്റെ നാമത്തില്‍ ഞാന്‍ ആരംഭിക്കുന്നു. അല്ലാഹുവിന്റെ എല്ലാ പവിത്ര നാമങ്ങളെയും മുന്‍നിര്‍ത്തിയാണ് ഇവിടെ പ്രാരംഭം കുറിക്കുന്നത്."
        },
        {
            "verse_id": "1:2",
            "text": "സ്തുതികളെല്ലാം ലോകരക്ഷിതാവായ അല്ലാഹുവിനാണ്."
        },
        {
            "verse_id": "1:3",
            "text": "പരമകാരുണികനും കരുണാനിധിയുമായവന്‍."
        },
        {
            "verse_id": "1:4",
            "text": "പ്രതിഫല ദിവസത്തിന്റെ ഉടമസ്ഥന്‍."
        },
        {
            "verse_id": "1:5",
            "text": "നിന്നെ മാത്രം ഞങ്ങള്‍ ആരാധിക്കുന്നു, നിന്നോട് മാത്രം ഞങ്ങള്‍ സഹായം തേടുന്നു."
        },
        {
            "verse_id": "1:6",
            "text": "ഞങ്ങളെ നീ നേര്‍വഴിയിലാക്കേണമേ."
        },
        {
            "verse_id": "1:7",
            "text": "നീ അനുഗ്രഹിച്ചവരുടെ വഴിയില്‍; കോപത്തിന്നിരയായവരുടെയോ വഴിപിഴച്ചവരുടെയോ വഴിയിലല്ല."
        },
        {
            "verse_id": "103:1",
            "text": "കാലം സാക്ഷി. മനുഷ്യന്റെ ജീവിതത്തിലെ ഓരോ നിമിഷവും അമൂല്യമാണ്, അതു കൊണ്ടുതന്നെയാണ് കാലത്തെ സാക്ഷിയാക്കി അല്ലാഹു സത്യം ചെയ്യുന്നത്."
        },
        {
            "verse_id": "103:2",
            "text": "തീര്‍ച്ചയായും മനുഷ്യന്‍ വലിയ നഷ്ടത്തിലാണ്. ഐഹികമായ സുഖങ്ങളില്‍ മാത്രം മുഴുകി പരലോകത്തെ അവഗണിക്കുന്നവനെല്ലാം നഷ്ടക്കാരനാകുന്നു."
        },
        {
            "verse_id": "103:3",
            "text": "സത്യവിശ്വാസം സ്വീകരിക്കുകയും സല്‍കര്‍മ്മങ്ങള്‍ അനുഷ്ഠിക്കുകയും, പരസ്പരം സത്യം കൊണ്ടും ക്ഷമ കൊണ്ടും ഉപദേശിക്കുകയും ചെയ്തവര്‍ മാത്രമാണ് ഈ നഷ്ടത്തില്‍ നിന്ന് ഒഴിവാക്കപ്പെട്ടത്."
        },
        {
            "verse_id": "108:1",
            "text": "തീര്‍ച്ചയായും നിനക്ക് നാം അല്‍കൗഥര്‍ (ധാരാളം നന്മകള്‍/സ്വര്‍ഗ്ഗത്തിലെ അരുവി) നല്‍കിയിരിക്കുന്നു."
        },
        {
            "verse_id": "108:2",
            "text": "അതിനാല്‍ നീ നിന്റെ രക്ഷിതാവിനായി നമസ്കരിക്കുകയും ബലി അര്‍പ്പിക്കുകയും ചെയ്യുക."
        },
        {
            "verse_id": "108:3",
            "text": "തീര്‍ച്ചയായും നിന്നോട് ശത്രുത വെച്ചുപുലര്‍ത്തുന്നവന്‍ തന്നെയാണ് വാലറ്റവന്‍ (എല്ലാ നന്മകളില്‍ നിന്നും വിച്ഛേദിക്കപ്പെട്ടവന്‍)."
        }
    ]

    # Run Tafsir indexing for English
    print("[SEED] Transforming and indexing Hilali & Muhsin Khan (EN)...")
    english_indexer = TafsirIndexer(embedding_model, source_english_id, "en")
    raw_english_tafsir = [TafsirEntryInputSchema(**t) for t in sample_tafsirs_english]
    english_chunks = await english_indexer.transform_and_chunk([t.model_dump() for t in raw_english_tafsir])

    async with AsyncSessionLocal() as session:
        await english_indexer.embed_and_load(
            chunks=english_chunks,
            qdrant_client=qdrant_client,
            db_session=session,
            collection_name=collection_name,
        )

    # Run Tafsir indexing for Malayalam
    print("[SEED] Transforming and indexing Malayalam Tafsir (ML)...")
    ml_indexer = TafsirIndexer(embedding_model, source_malayalam_id, "ml")
    raw_ml_tafsir = [TafsirEntryInputSchema(**t) for t in sample_tafsirs_malayalam]
    ml_chunks = await ml_indexer.transform_and_chunk([t.model_dump() for t in raw_ml_tafsir])

    async with AsyncSessionLocal() as session:
        await ml_indexer.embed_and_load(
            chunks=ml_chunks,
            qdrant_client=qdrant_client,
            db_session=session,
            collection_name=collection_name,
        )

    print("[SEED] Database seeding successfully completed!")
    await qdrant_client.close()


if __name__ == "__main__":
    asyncio.run(seed_database())
