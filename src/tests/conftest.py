# The API test modules replace langchain_core with a Mock in sys.modules.
# Import the real splitter first so it keeps its real dependencies.
import langchain_text_splitters  # noqa: F401
