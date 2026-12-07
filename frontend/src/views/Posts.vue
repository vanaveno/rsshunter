<template>
  <div class="min-h-screen bg-gray-900 text-white p-4 sm:p-8">
    <div
      class="flex flex-col sm:flex-row justify-between items-center mb-8 gap-4"
    >
      <h1 class="text-2xl font-bold text-cyan-400">Články</h1>
    </div>

    <!-- Filtry -->
    <div
      class="bg-gray-800 rounded-lg p-4 mb-6  gap-4 items-center"
    >
    <div class="flex flex-col sm:flex-row w-full sm:w-auto gap-2 ">
      <input
        v-model="searchQuery"
        type="text"
        placeholder="Hledat (česky, originál, ID článku)…"
        class="bg-gray-700 text-white p-2 rounded border border-gray-600 w-full sm:flex-1"
        @keyup.enter="applyFilters"
      />
         <button
          @click="applyFilters"
          class="bg-cyan-600 hover:bg-cyan-500 px-4 py-2 rounded flex-1 sm:flex-none"
        >
          Filtrovat
        </button>
        <button
          @click="resetFilters"
          class="bg-gray-600 hover:bg-gray-500 px-4 py-2 rounded flex-1 sm:flex-none"
        >
          Reset
        </button>
      </div>
      
      <div class="flex flex-col sm:flex-row w-full sm:w-auto gap-2 pt-4 item-center">
        <select
          v-model="filterSource"
          class="bg-gray-700 text-white p-2 rounded border border-gray-600 w-full sm:w-auto"
        >
          <option value="">Všechny zdroje</option>
          <option v-for="s in sources" :key="s.id" :value="s.name">
            {{ s.name }}
          </option>
        </select>
          <select
          v-model="filterLike"
          class="bg-gray-700 text-white p-2 rounded border border-gray-600 w-full sm:w-auto"
        >
          <option value="">Všechna hodnocení (bez 👎)</option>
          <option value="1">👍 Líbí se</option>
          <option value="-1">👎 Nelíbí se</option>
          <option value="0">Nehodnoceno</option>
        </select>
        <select
          v-model="filterLang"
          class="bg-gray-700 text-white p-2 rounded border border-gray-600 w-full sm:w-auto"
        >
          <option value="">Všechny jazyky</option>
          <option v-for="l in langs" :key="l.lang" :value="l.lang">
            {{ l.lang.toUpperCase() }} ({{ l.count }})
          </option>
        </select>
        <input
          v-model="filterCategory"
          type="text"
          placeholder="Kategorie"
          class="bg-gray-700 text-white p-2 rounded border border-gray-600 w-full sm:w-48"
          @keyup.enter="applyFilters"
        />

        <select
          v-model="sortBy"
          class="bg-gray-700 text-white p-2 rounded border border-gray-600 w-full sm:w-auto"
        >
          <option value="desc">Od nejnovějších</option>
          <option value="asc">Od nejstarších</option>
        </select>
        <input
          v-model="dateFrom"
          type="date"
          class="bg-gray-700 text-white p-2 rounded border border-gray-600 w-full sm:w-auto"
        />
        <input
          v-model="dateTo"
          type="date"
          class="bg-gray-700 text-white p-2 rounded border border-gray-600 w-full sm:w-auto"
        />

     </div>

    </div>

    <div>

                   
    </div>

    <div
      v-if="loading && posts.length === 0"
      class="text-center text-gray-400 py-6"
    >
      Načítám…
    </div>

    <!-- Tabulka (na mobilu karty) -->
    <div v-else class="bg-gray-800 rounded-lg">
      <!-- Tabulka (desktop) -->
      <div class="hidden md:block">
        <table class="w-full text-left">
          <thead class="bg-gray-700 text-gray-400 text-sm uppercase">
            <tr>
              <th class="p-3">Datum</th>
              <th class="p-3">Zdroj</th>
              <th class="p-3">Jazyk</th>
              <th class="p-3">Titulek</th>
              <th class="p-3">Překlad</th>
              <th class="p-3">Hodnocení</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="post in posts"
              :key="post.id"
              :data-post-id="post.id"
              class="border-b border-gray-700 hover:bg-gray-750 transition-colors duration-500"
              :class="{
                'bg-yellow-900 bg-opacity-20':
                  post.priority === 1 && highlightedPostId !== post.id,
                'bg-cyan-900 bg-opacity-40': highlightedPostId === post.id,
              }"
            >
              <td class="p-3 text-sm">
                {{ formatDate(post.published || post.fetched_at) }}
              </td>
              <td class="p-3 font-bold">{{ post.source }}</td>
              <td class="p-3 text-sm text-gray-400">
                {{ post.lang?.toUpperCase() || "-" }}
              </td>
              <td class="p-3">
                <div class="relative group inline-block max-w-full">
                  <!-- POPUP S AI SHRNUTÍM (jen na PC, zvětšený, s velkým písmem) -->
                  <div
                    v-if="post.ai_summary || post.tx_summary || post.summary"
                    class="hidden md:block pointer-events-none opacity-0 group-hover:opacity-100 transition-opacity duration-150 invisible group-hover:visible absolute bottom-full left-0 mb-2 z-[999] w-[800px] max-w-[90vw] rounded-md border border-slate-600 bg-slate-900/95 p-4 text-base leading-relaxed text-slate-100 shadow-2xl whitespace-normal"
                  >
                    <div
                      v-if="post.ai_summary"
                      class="font-semibold text-sky-300 mb-2"
                    >
                      AI shrnutí
                    </div>
                    <div>
                      {{ post.ai_summary || post.tx_summary || post.summary }}
                    </div>
                  </div>

                  <!-- Hlavní titulek (odkaz na detail) -->
                  <router-link
                    :to="`/posts/${post.id}`"
                    class="font-medium text-sky-400 hover:text-sky-300 hover:underline block"
                    @click="saveScrollPosition(post.id)"
                  >
                    {{ post.tx_title || post.title }}
                  </router-link>
                </div>
              </td>
              <td class="p-3">
                <span
                  v-if="post.tx_title"
                  class="bg-green-600 px-2 py-1 rounded text-xs"
                  >Přeloženo</span
                >
                <span v-else class="bg-yellow-600 px-2 py-1 rounded text-xs"
                  >Čeká</span
                >
              </td>
              <td class="p-3">
                <div class="flex items-center gap-4">
                  <button
                    @click="likePost(post.id, 1)"
                    :class="
                      post.like_status === 1
                        ? 'text-yellow-400'
                        : 'text-gray-500 hover:text-yellow-400'
                    "
                  >
                    <i class="fas fa-thumbs-up text-2xl"></i>
                  </button>
                  <button
                    @click="likePost(post.id, -1)"
                    :class="
                      post.like_status === -1
                        ? 'text-red-500'
                        : 'text-gray-500 hover:text-red-400'
                    "
                  >
                    <i class="fas fa-thumbs-down text-2xl"></i>
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- Mobilní karty -->
      <div class="md:hidden space-y-4 p-4">
        <div
          v-for="post in posts"
          :key="post.id"
          :data-post-id="post.id"
          class="bg-gray-700 rounded-lg p-4 flex flex-col gap-2 transition-colors duration-500"
          :class="{
            'border border-yellow-500':
              post.priority === 1 && highlightedPostId !== post.id,
            'border-2 border-cyan-400 bg-gray-600':
              highlightedPostId === post.id,
          }"
        >
          <div class="flex justify-between items-start">
            <router-link
              :to="`/posts/${post.id}`"
              :class="{
                'text-red-500 font-bold':
                  post.disliked_at && getDaysLeft(post.disliked_at) <= 7,
                'text-cyan-400 hover:underline font-bold text-lg': !(
                  post.disliked_at && getDaysLeft(post.disliked_at) <= 7
                ),
              }"
              @click="saveScrollPosition(post.id)"
            >
              <i
                v-if="post.priority === 1"
                class="fas fa-star text-yellow-400 mr-1"
              ></i>
              {{ post.tx_title || post.title }}
            </router-link>
            <span
              v-if="post.disliked_at && getDaysLeft(post.disliked_at) <= 7"
              class="text-red-500 text-xs"
              >(smazání za {{ getDaysLeft(post.disliked_at) }} dní)</span
            >
          </div>
          <div class="text-sm text-gray-400">
            {{ post.source }} | {{ post.lang?.toUpperCase() }}
          </div>
          <div class="text-sm text-gray-500">
            {{ formatDate(post.published || post.fetched_at) }}
          </div>
          <div class="flex justify-between items-center mt-2">
            <span
              v-if="post.tx_title"
              class="bg-green-600 px-2 py-1 rounded text-xs"
              >Přeloženo</span
            >
            <span v-else class="bg-yellow-600 px-2 py-1 rounded text-xs"
              >Čeká</span
            >
            <div class="flex gap-6">
              <button
                @click="likePost(post.id, 1)"
                :class="
                  post.like_status === 1
                    ? 'text-yellow-400'
                    : 'text-gray-500 hover:text-yellow-400'
                "
              >
                <i class="fas fa-thumbs-up text-3xl"></i>
              </button>
              <button
                @click="likePost(post.id, -1)"
                :class="
                  post.like_status === -1
                    ? 'text-red-500'
                    : 'text-gray-500 hover:text-red-400'
                "
              >
                <i class="fas fa-thumbs-down text-3xl"></i>
              </button>
            </div>
          </div>
        </div>
      </div>

      <div v-if="posts.length === 0" class="p-6 text-center text-gray-500">
        Žádné články nenalezeny.
      </div>
    </div>

    <div v-if="loadingMore" class="text-center text-gray-400 py-4">
      Načítám další…
    </div>
    <div
      v-if="!hasMore && posts.length > 0"
      class="text-center text-gray-500 py-4"
    >
      ✅ Všechny články načteny ({{ total }})
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, watch, nextTick } from "vue";
import axios from "axios";

const posts = ref([]);
const sources = ref([]);
const langs = ref([]);
const total = ref(0);
const loading = ref(false);
const loadingMore = ref(false);
const hasMore = ref(true);
const limit = ref(20);
const offset = ref(0);

const searchQuery = ref("");
const filterSource = ref("");
const filterLang = ref("");
const filterCategory = ref("");
const filterLike = ref("");
const sortBy = ref("desc");
const dateFrom = ref("");
const dateTo = ref("");

const isInitializing = ref(true);
const highlightedPostId = ref(null);

// ═══════════════════════════════════════════════════════════
// PAMATOVÁNÍ SI FILTRŮ A POZICE
// ═══════════════════════════════════════════════════════════

const saveFilters = () => {
  localStorage.setItem(
    "posts_filters",
    JSON.stringify({
      source: filterSource.value,
      lang: filterLang.value,
      category: filterCategory.value,
      like: filterLike.value, // <--- NOVÉ
      q: searchQuery.value,
      sort: sortBy.value,
      dateFrom: dateFrom.value,
      dateTo: dateTo.value,
    }),
  );
};

const loadFilters = () => {
  const saved = localStorage.getItem("posts_filters");
  if (saved) {
    try {
      const f = JSON.parse(saved);
      filterSource.value = f.source || "";
      filterLang.value = f.lang || "";
      filterCategory.value = f.category || "";
      filterLike.value = f.like || ""; 
      searchQuery.value = f.q || "";
      sortBy.value = f.sort || "desc";
      dateFrom.value = f.dateFrom || "";
      dateTo.value = f.dateTo || "";
    } catch (e) {
      console.error("Chyba načítání filtrů:", e);
    }
  }
};

const saveScrollPosition = (clickedPostId) => {
  saveFilters();
  if (clickedPostId) {
    localStorage.setItem("posts_scroll_id", String(clickedPostId));
  }
  const loadedCount = Math.max(posts.value.length, limit.value);
  localStorage.setItem("posts_loaded_count", String(loadedCount));
};

const scrollToSavedPost = async (savedId) => {
  await nextTick();
  await new Promise((resolve) =>
    requestAnimationFrame(() => requestAnimationFrame(resolve)),
  );

  const candidates = document.querySelectorAll(
    `[data-post-id="${CSS.escape(String(savedId))}"]`,
  );
  for (const el of candidates) {
    if (el.offsetParent !== null) {
      el.scrollIntoView({ block: "center", behavior: "instant" });
      highlightedPostId.value = savedId;
      setTimeout(() => {
        if (highlightedPostId.value === savedId) {
          highlightedPostId.value = null;
        }
      }, 2500);
      break;
    }
  }
};

const restoreToSavedPost = async (savedId, savedCount) => {
  if (!savedId) return false;

  const targetCount = Math.max(savedCount || 0, limit.value);
  await loadPosts(false, targetCount);

  let safety = 0;
  while (
    !posts.value.some((p) => String(p.id) === String(savedId)) &&
    hasMore.value &&
    safety < 15
  ) {
    await loadPosts(true, Math.max(limit.value, 50));
    safety++;
  }

  if (!posts.value.some((p) => String(p.id) === String(savedId))) {
    return false;
  }

  await scrollToSavedPost(savedId);
  return true;
};

const clearScrollPosition = () => {
  localStorage.removeItem("posts_scroll_id");
  localStorage.removeItem("posts_loaded_count");
};

// ═══════════════════════════════════════════════════════════
// NAČÍTÁNÍ DAT
// ═══════════════════════════════════════════════════════════

const loadSources = async () => {
  try {
    const res = await axios.get("/api/sources");
    sources.value = res.data.filter((s) => s.is_active);
  } catch (err) {
    console.error(err);
  }
};

const loadLangs = async () => {
  try {
    const res = await axios.get("/api/posts/langs");
    langs.value = res.data;
  } catch (err) {
    console.error(err);
  }
};

const loadPosts = async (append = false, customLimit = null) => {
  if (append) {
    loadingMore.value = true;
  } else {
    loading.value = true;
    offset.value = 0;
  }

  try {
    const params = {
      limit: customLimit || limit.value,
      offset: offset.value,
    };
    if (filterSource.value) params.source = filterSource.value;
    if (filterLang.value) params.lang = filterLang.value;
    if (filterCategory.value) params.category = filterCategory.value;
    if (filterLike.value !== "") params.like_status = Number(filterLike.value);
    if (searchQuery.value.trim()) params.q = searchQuery.value.trim();
    if (sortBy.value) params.sort_by = sortBy.value;
    if (dateFrom.value) params.date_from = dateFrom.value;
    if (dateTo.value) params.date_to = dateTo.value;

    const res = await axios.get("/api/posts", { params });

    if (append) {
      const existingIds = new Set(posts.value.map((p) => p.id));
      const newItems = res.data.items.filter((p) => !existingIds.has(p.id));
      posts.value = [...posts.value, ...newItems];
    } else {
      posts.value = res.data.items;
    }

    total.value = res.data.total;
    offset.value = posts.value.length;
    hasMore.value = posts.value.length < total.value;
  } catch (err) {
    console.error(err);
  } finally {
    loading.value = false;
    loadingMore.value = false;
  }
};

const loadMore = () => {
  if (loadingMore.value || loading.value || !hasMore.value) return;
  loadPosts(true);
};

const handleScroll = () => {
  const scrollTop = window.scrollY || document.documentElement.scrollTop;
  const scrollHeight = document.documentElement.scrollHeight;
  const clientHeight = window.innerHeight;
  if (scrollTop + clientHeight >= scrollHeight - 200) {
    loadMore();
  }
};

const applyFilters = () => {
  saveFilters();
  clearScrollPosition();
  loadPosts(false);
};

const resetFilters = () => {
  isInitializing.value = true;
  filterSource.value = "";
  filterLang.value = "";
  filterCategory.value = "";
  filterLike.value = "";
  searchQuery.value = "";
  sortBy.value = "desc";
  dateFrom.value = "";
  dateTo.value = "";
  saveFilters();
  clearScrollPosition();
  loadPosts(false).finally(() => {
    isInitializing.value = false;
  });
};

watch(
  [filterSource, filterLang, filterCategory, sortBy, dateFrom, dateTo, filterLike],
  () => {
    if (isInitializing.value) return;
    saveFilters();
    clearScrollPosition();
    loadPosts(false);
  },
);

let searchTimeout = null;
watch(searchQuery, () => {
  if (isInitializing.value) return;
  clearTimeout(searchTimeout);
  searchTimeout = setTimeout(() => {
    saveFilters();
    clearScrollPosition();
    loadPosts(false);
  }, 500);
});

const likePost = async (id, likeStatus) => {
  const post = posts.value.find((p) => p.id === id);
  if (!post) return;

  // Toggle: pokud kliknu na stejné hodnocení, vrátím na 0 (neutrál)
  const newStatus = post.like_status === likeStatus ? 0 : likeStatus;

  try {
    await axios.put(`/api/posts/${id}/like`, { like_status: newStatus });

    post.like_status = newStatus;
    if (newStatus === 1) {
      post.priority = 1;
      post.disliked_at = null;
    } else if (newStatus === -1) {
      post.priority = 0;
      post.disliked_at = new Date().toISOString();
    } else {
      post.priority = 2;
      post.disliked_at = null;
    }
  } catch (err) {
    console.error(err);
  }
};

const getDaysLeft = (dislikedAt) => {
  if (!dislikedAt) return 999;
  const now = new Date();
  const deleted = new Date(dislikedAt);
  const diffMs = 30 * 24 * 60 * 60 * 1000 - (now - deleted);
  const diffDays = Math.ceil(diffMs / (24 * 60 * 60 * 1000));
  return Math.max(0, diffDays);
};

const formatDate = (iso) => {
  if (!iso) return "-";
  const d = new Date(iso);
  return (
    d.toLocaleDateString("cs-CZ") +
    " " +
    d.toLocaleTimeString("cs-CZ", { hour: "2-digit", minute: "2-digit" })
  );
};

// ═══════════════════════════════════════════════════════════
// ŽIVOTNÍ CYKLUS
// ═══════════════════════════════════════════════════════════

onMounted(async () => {
  if ("scrollRestoration" in history) {
    history.scrollRestoration = "manual";
  }

  axios.defaults.headers.common["Authorization"] =
    `Bearer ${localStorage.getItem("token")}`;

  loadFilters();
  await Promise.all([loadSources(), loadLangs()]);

  const savedId = localStorage.getItem("posts_scroll_id");
  const savedCount = parseInt(
    localStorage.getItem("posts_loaded_count") || "0",
    10,
  );

  if (savedId) {
    await restoreToSavedPost(savedId, savedCount);
    clearScrollPosition();
  } else {
    await loadPosts(false);
  }

  isInitializing.value = false;
  window.addEventListener("scroll", handleScroll);
});

onUnmounted(() => {
  window.removeEventListener("scroll", handleScroll);
});
</script>
