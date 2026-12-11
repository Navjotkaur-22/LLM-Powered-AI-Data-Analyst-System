import plotly.express as px
import plotly.figure_factory as ff

def create_histogram(df, column):
    fig = px.histogram(df, x=column)
    return fig


def create_bar_chart(df, column):
    value_counts = df[column].value_counts().head(100).rename_axis("value").reset_index(name="frequency")
    value_counts.columns = ["value", "frequency"]

    fig = px.bar(value_counts, x="value", y="frequency")
    return fig


def create_line_chart(df, column):
    value_counts = df[column].value_counts().head(100).rename_axis("value").reset_index(name="frequency")
    value_counts.columns = ["value", "frequency"]

    value_counts = value_counts.sort_values("value")
    fig = px.line(value_counts, x="value", y="frequency", title="Value frequency (not a time-series trend)")
    return fig


def create_scatter_plot(df, col1, col2):
    fig = px.scatter(df, x=col1, y=col2)
    return fig


def create_correlation_heatmap(df):

    numeric_df = df.select_dtypes(include=["number"])

    if numeric_df.shape[1] < 2:
        raise ValueError("Correlation requires at least two numeric columns")
    corr = numeric_df.corr()

    fig = ff.create_annotated_heatmap(
        z=corr.values,
        x=list(corr.columns),
        y=list(corr.index),
        annotation_text=corr.round(2).values,
        showscale=True
    )

    return fig