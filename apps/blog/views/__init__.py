from .api import CategoryQuickAddApiView, EmbedResolveApiView, MediaBrowseApiView, MediaUploadApiView  # noqa: F401
from .media import MediaDeleteView, MediaListView, MediaUpdateView, MediaUploadView  # noqa: F401
from .posts import (  # noqa: F401
    PostBulkView, PostCreateView, PostDeleteView, PostDetailView, PostEmptyTrashView, PostListView,
    PostRestoreView, PostRevisionRestoreView, PostRevisionsView, PostTrashView, PostUpdateView,
)
from .taxonomy import (  # noqa: F401
    CategoryCreateView, CategoryDeleteView, CategoryListView, CategoryUpdateView,
    TagCreateView, TagDeleteView, TagListView, TagUpdateView,
)
