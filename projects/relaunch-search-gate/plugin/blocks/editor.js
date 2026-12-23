(function (blocks, element, ServerSideRender) {
  ['search-gate/faq', 'search-gate/savings'].forEach(function (name) {
    blocks.registerBlockType(name, {
      edit: function () { return element.createElement(ServerSideRender, { block: name }); },
      save: function () { return null; },
    });
  });
})(window.wp.blocks, window.wp.element, window.wp.serverSideRender);
