<script lang="ts">
  import { page } from '$app/state';
</script>

<main>
  <h1>{page.status === 404 ? 'There is no page at this address.' : 'Something went wrong on the server.'}</h1>
  <p class="lead"><a href="/">Back to the contract change</a></p>
</main>
