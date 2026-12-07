<template>
  <div class="min-h-screen bg-gray-900 text-white p-4 sm:p-8">
    <div class="flex justify-between items-center mb-8">
      <h1 class="text-2xl font-bold text-cyan-400">Detail článku</h1>
    </div>

    <div v-if="loading" class="text-center text-gray-400 py-10">Načítám...</div>
    <div v-else-if="error" class="text-red-400 text-center py-10">
      {{ error }}
    </div>

    <div v-else class="space-y-6">
      <!-- HLAVIČKA: Titulek + stav -->
      <div class="bg-gray-800 rounded-lg p-4 sm:p-6">
        <h1 class="text-2xl font-bold text-white mb-2">
          {{ post.tx_title || post.title }}
        </h1>
        <div class="flex flex-wrap items-center gap-2 text-sm">
          <span class="text-gray-400">Zdroj:</span>
          <span class="font-bold text-cyan-400">{{ post.source }}</span>
          <span class="text-gray-400">|</span>
          <span class="text-gray-400">Jazyk:</span>
          <span class="font-bold">{{ post.lang?.toUpperCase() || "-" }}</span>
          <span class="text-gray-400">|</span>
          <span class="text-gray-400">Datum:</span>
          <span>{{ formatDate(post.published || post.fetched_at) }}</span>
        </div>
        <div class="mt-4 flex flex-wrap items-center gap-2">
          <span class="text-gray-400">Stav překladu:</span>
          <span
            v-if="post.tx_title && post.tx_title !== '[vyhozeno]'"
            class="bg-green-600 px-3 py-1 rounded text-sm font-bold"
            >Přeloženo</span
          >
          <span
            v-else-if="post.tx_title === '[vyhozeno]'"
            class="bg-gray-600 px-3 py-1 rounded text-sm font-bold"
            >Vyhozeno z fronty</span
          >
          <span v-else class="bg-yellow-600 px-3 py-1 rounded text-sm font-bold"
            >Čeká na překlad</span
          >
        </div>

        <!-- NOVÉ: Tlačítka pro hodnocení -->
        <div class="mt-4 flex items-center gap-4">
          <span class="text-gray-400">Hodnocení:</span>
          <button
            @click="likePost(1)"
            :class="
              post.like_status === 1
                ? 'text-yellow-400'
                : 'text-gray-500 hover:text-yellow-400'
            "
          >
            <i class="fas fa-thumbs-up text-2xl"></i>
          </button>
          <button
            @click="likePost(-1)"
            :class="
              post.like_status === -1
                ? 'text-red-500'
                : 'text-gray-500 hover:text-red-400'
            "
          >
            <i class="fas fa-thumbs-down text-2xl"></i>
          </button>

          <span v-if="post.like_status === 1" class="text-green-400 text-sm"
            >Líbí se</span
          >
          <span v-else-if="post.like_status === -1" class="text-red-400 text-sm"
            >Nelíbí se</span
          >
          <span v-else class="text-gray-500 text-sm">Nehodnoceno</span>
        </div>
      </div>

      <!-- AI SUMMARY (Ollama) -->
      <div
        v-if="post.ai_summary"
        class="bg-gray-800 rounded-lg p-4 sm:p-6 border-l-4 border-cyan-500"
      >
        <h2 class="text-lg font-bold text-cyan-400 mb-2">🤖 AI shrnutí</h2>
        <p class="text-gray-300 whitespace-pre-wrap">{{ post.ai_summary }}</p>
      </div>

      <!-- KLÍČOVÁ SLOVA (KeyBERT) -->
      <div
        v-if="parsedKeywords.length > 0"
        class="bg-gray-800 rounded-lg p-4 sm:p-6"
      >
        <h2 class="text-lg font-bold text-cyan-400 mb-2">🔑 Klíčová slova</h2>
        <div class="flex flex-wrap gap-2">
          <span
            v-for="kw in parsedKeywords"
            :key="kw.word"
            class="bg-cyan-900 text-cyan-300 px-3 py-1 rounded text-sm border border-cyan-700"
          >
            {{ kw.word }}
            <span class="text-cyan-500 text-xs"
              >{{ Math.round(kw.score * 100) }}%</span
            >
          </span>
        </div>
      </div>

      <!-- ENTITY (NER) -->
      <div
        v-if="parsedEntities.length > 0"
        class="bg-gray-800 rounded-lg p-4 sm:p-6"
      >
        <h2 class="text-lg font-bold text-cyan-400 mb-2">
          👤 Entity (osoby, organizace)
        </h2>
        <div class="flex flex-wrap gap-2">
          <span
            v-for="(ent, i) in parsedEntities"
            :key="i"
            class="bg-purple-900 text-purple-300 px-3 py-1 rounded text-sm border border-purple-700"
          >
            {{ ent.text }}
            <span class="text-purple-500 text-xs">{{ ent.type }}</span>
          </span>
        </div>
      </div>

      <!-- BERT KLASIFIKACE -->
      <div v-if="post.bert_label" class="bg-gray-800 rounded-lg p-4 sm:p-6">
        <h2 class="text-lg font-bold text-cyan-400 mb-2">🏷️ Klasifikace</h2>
        <p class="text-gray-300 flex items-center gap-4">
          <span
            class="bg-blue-900 text-blue-300 px-3 py-1 rounded border border-blue-700"
            >{{ post.bert_label }}</span
          >
          <span class="text-gray-500 text-sm"
            >skóre: {{ (post.bert_score * 100).toFixed(1) }}%</span
          >
        </p>
      </div>

      <!-- PŘELOŽENÉ SUMMARY -->
      <div v-if="post.tx_summary" class="bg-gray-800 rounded-lg p-4 sm:p-6">
        <h2 class="text-lg font-bold text-cyan-400 mb-2">
          🇨🇿 Přeložené summary
        </h2>
        <p class="text-gray-300 whitespace-pre-wrap">{{ post.tx_summary }}</p>
      </div>

      <!-- PŮVODNÍ SUMMARY (pokud není přeložené) -->
      <div v-else-if="post.summary" class="bg-gray-800 rounded-lg p-4 sm:p-6">
        <h2 class="text-lg font-bold text-cyan-400 mb-2">📄 Původní summary</h2>
        <p class="text-gray-300 whitespace-pre-wrap">{{ post.summary }}</p>
      </div>

      <!-- OBRÁZEK -->
      <div v-if="post.image_url" class="bg-gray-800 rounded-lg p-4 sm:p-6">
        <h2 class="text-lg font-bold text-cyan-400 mb-2">🖼️ Obrázek</h2>
        <img
          :src="post.image_url"
          alt="Obrázek článku"
          class="w-full max-w-2xl mx-auto rounded-lg shadow-lg"
        />
      </div>

      <!-- PŘELOŽENÝ OBSAH -->
      <div v-if="post.tx_content" class="bg-gray-800 rounded-lg p-4 sm:p-6">
        <h2 class="text-lg font-bold text-cyan-400 mb-2">
          🇨🇿 Přeložený obsah ({{ post.tx_content.length }} znaků)
        </h2>
        <pre class="mt-4 whitespace-pre-wrap text-sm text-gray-300">{{
          post.tx_content
        }}</pre>
      </div>

      <!-- PŮVODNÍ OBSAH (pokud není přeložený) -->
      <div v-else-if="post.content" class="bg-gray-800 rounded-lg p-4 sm:p-6">
        <h2 class="text-lg font-bold text-cyan-400 mb-2">
          📄 Původní obsah ({{ post.content.length }} znaků)
        </h2>
        <pre class="mt-4 whitespace-pre-wrap text-sm text-gray-300">{{
          post.content
        }}</pre>
      </div>

      <!-- METADATA (až dole) -->
      <div class="bg-gray-800 rounded-lg p-4 sm:p-6 overflow-x-auto">
        <h2 class="text-lg font-bold text-cyan-400 mb-4">Metadata</h2>
        <table class="w-full text-left min-w-[600px]">
          <tbody>
            <tr
              v-for="(value, key) in metadata"
              :key="key"
              class="border-b border-gray-700"
            >
              <td class="p-3 font-bold text-cyan-400 w-1/4 align-top">
                {{ key }}
              </td>
              <td class="p-3 break-words">
                <span
                  v-if="value === null || value === ''"
                  class="text-gray-500 italic"
                  >(prázdné)</span
                >
                <a
                  v-else-if="key === 'link'"
                  :href="value"
                  target="_blank"
                  class="text-cyan-400 hover:underline"
                  >{{ value }}</a
                >
                <span v-else>{{ value }}</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- PLOVOUCÍ CHAT -->
    <div class="fixed bottom-6 right-6 z-50">
      <!-- Bublina (zavřený chat) -->
      <button
        v-if="!chatOpen"
        @click="chatOpen = true"
        class="bg-cyan-600 hover:bg-cyan-500 text-white rounded-full p-4 shadow-lg flex items-center justify-center"
      >
        <i class="fas fa-comment text-2xl"></i>
      </button>

      <!-- Rozbalený chat -->
      <div
        v-if="chatOpen"
        class="bg-gray-800 rounded-lg shadow-2xl w-96 h-[600px] flex flex-col"
      >
        <div
          class="p-4 border-b border-gray-700 flex justify-between items-center"
        >
          <h3 class="font-bold text-cyan-400">Chat o článku</h3>
          <button
            @click="chatOpen = false"
            class="text-gray-400 hover:text-white"
          >
            <i class="fas fa-times"></i>
          </button>
        </div>

        <div class="flex-1 p-4 overflow-y-auto space-y-2" ref="chatContainer">
          <div
            v-for="(msg, i) in chatMessages"
            :key="i"
            :class="msg.role === 'user' ? 'text-right' : 'text-left'"
          >
            <div
              class="inline-block p-3 rounded-lg max-w-[80%]"
              :class="msg.role === 'user' ? 'bg-cyan-700' : 'bg-gray-700'"
            >
              <div v-html="formatText(msg.text)"></div>
            </div>
          </div>
          <div v-if="isChatLoading" class="text-left">
            <div class="inline-block p-3 rounded-lg bg-gray-700">
              <i class="fas fa-spinner fa-spin"></i> Přemýšlím...
            </div>
          </div>
        </div>

        <div class="p-4 border-t border-gray-700 flex gap-2">
          <input
            v-model="chatInput"
            @keyup.enter="sendMessage"
            type="text"
            placeholder="Napište dotaz..."
            class="flex-1 bg-gray-700 text-white p-2 rounded border border-gray-600"
          />
          <button
            @click="sendMessage"
            :disabled="isChatLoading"
            class="bg-cyan-600 hover:bg-cyan-500 px-4 py-2 rounded font-bold disabled:opacity-50"
          >
            Odeslat
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, nextTick } from "vue";
import { useRoute } from "vue-router";
import axios from "axios";

const route = useRoute();
const post = ref({});
const loading = ref(true);
const error = ref("");

// Chat
const chatOpen = ref(false);
const chatMessages = ref([]);
const chatInput = ref("");
const isChatLoading = ref(false);
const chatContainer = ref(null);

// Pole, která nechceme zobrazovat v meta datech (jsou zobrazena výše nebo jsou moc dlouhá)
const HEAVY_FIELDS = [
  "content",
  "tx_content",
  "summary",
  "tx_summary",
  "ai_summary",
  "keywords",
  "bert_entities",
];

const metadata = computed(() => {
  const m = {};
  for (const [k, v] of Object.entries(post.value)) {
    if (!HEAVY_FIELDS.includes(k)) m[k] = v;
  }
  return m;
});

// Parsování JSON stringů z DB
const parsedKeywords = computed(() => {
  if (!post.value.keywords) return [];
  try {
    const parsed = JSON.parse(post.value.keywords);
    return Array.isArray(parsed) ? parsed : [];
  } catch (e) {
    console.error("Chyba parsování keywords:", e);
    return [];
  }
});

const parsedEntities = computed(() => {
  if (!post.value.bert_entities) return [];
  try {
    const parsed = JSON.parse(post.value.bert_entities);
    return Array.isArray(parsed) ? parsed : [];
  } catch (e) {
    console.error("Chyba parsování entit:", e);
    return [];
  }
});

const formatDate = (iso) => {
  if (!iso) return "-";
  const d = new Date(iso);
  return (
    d.toLocaleDateString("cs-CZ") +
    " " +
    d.toLocaleTimeString("cs-CZ", { hour: "2-digit", minute: "2-digit" })
  );
};

const loadPost = async () => {
  loading.value = true;
  try {
    const res = await axios.get(`/api/posts/${route.params.id}`);
    post.value = res.data;
  } catch (err) {
    error.value =
      "Nepodařilo se načíst článek. " +
      (err.response?.data?.detail || err.message);
  } finally {
    loading.value = false;
  }
};

// Formátování textu v chatu (URL -> odkazy, **text** -> strong)
const formatText = (text) => {
  if (!text) return "";
  let formatted = text.replace(
    /\*\*(.*?)\*\*/g,
    '<strong class="text-purple-400">$1</strong>',
  );
  formatted = formatted.replace(
    /(https?:\/\/[^\s<]+)/g,
    '<a href="$1" target="_blank" rel="noopener noreferrer" class="text-cyan-400 hover:underline">$1</a>',
  );
  return formatted;
};

// Odeslání zprávy
const sendMessage = async () => {
  if (!chatInput.value.trim()) return;
  const userMsg = chatInput.value;
  chatMessages.value.push({ role: "user", text: userMsg });
  chatInput.value = "";
  isChatLoading.value = true;

  // Scroll dolů
  await nextTick();
  if (chatContainer.value)
    chatContainer.value.scrollTop = chatContainer.value.scrollHeight;

  try {
    // Tady voláme API pro chat o článku
    const res = await axios.post(`/api/posts/${route.params.id}/chat`, {
      message: userMsg,
    });
    chatMessages.value.push({ role: "ai", text: res.data.answer });
  } catch (err) {
    chatMessages.value.push({
      role: "ai",
      text: "Chyba: " + (err.response?.data?.detail || err.message),
    });
  } finally {
    isChatLoading.value = false;
    await nextTick();
    if (chatContainer.value)
      chatContainer.value.scrollTop = chatContainer.value.scrollHeight;
  }
};

const likePost = async (likeStatus) => {
  const newStatus = post.value.like_status === likeStatus ? 0 : likeStatus;

  try {
    await axios.put(`/api/posts/${route.params.id}/like`, {
      like_status: newStatus,
    });

    post.value.like_status = newStatus;
    if (newStatus === 1) {
      post.value.priority = 1;
      post.value.disliked_at = null;
    } else if (newStatus === -1) {
      post.value.priority = 0;
      post.value.disliked_at = new Date().toISOString();
    } else {
      post.value.priority = 2;
      post.value.disliked_at = null;
    }
  } catch (err) {
    alert("Chyba: " + (err.response?.data?.detail || err.message));
  }
};

onMounted(async () => {
  axios.defaults.headers.common["Authorization"] =
    `Bearer ${localStorage.getItem("token")}`;
  await loadPost();
});
</script>
